"""Offline pytest suite verifying all 12 OpenAI Agents SDK components."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from agents import GuardrailFunctionOutput, RunContextWrapper, SQLiteSession
from agents.exceptions import (
    InputGuardrailTripwireTriggered,
    MaxTurnsExceeded,
    ModelBehaviorError,
    OutputGuardrailTripwireTriggered,
)
from agents.guardrail import InputGuardrailResult, OutputGuardrailResult
from agents.tool_context import ToolContext

from src.agents_system import (
    academic_input_safety_agent,
    academic_output_safety_agent,
    coordinator_agent,
    quiz_agent,
    research_agent,
    study_planner_agent,
)
from src.context.student_context import (
    StudentContext,
    coordinator_instructions,
    create_default_student_context,
    quiz_instructions,
    research_instructions,
    study_planner_instructions,
)
from src.guardrails.academic_guardrails import (
    _serialize_output,
    academic_input_guardrail,
    academic_output_guardrail,
)
from src.models.schemas import (
    HandoffReason,
    QuizQuestion,
    QuizResponse,
    ResearchSummary,
    SafetyCheckResult,
    StudyPlan,
    StudyTask,
)
from src.tools.quiz_tools import (
    get_past_quiz_scores,
    grade_quiz_answers,
    submit_official_progress_report,
)
from src.tools.research_tools import (
    fetch_external_paper,
    format_academic_citation,
    paper_fetch_error_handler,
    search_academic_knowledge_base,
)
from src.tools.study_tools import (
    calculate_study_priority,
    commit_study_schedule_to_calendar,
    get_student_courses,
)
from src.tracing.local_tracer import LocalAcademicTracingProcessor
from src.workflows.runner_service import format_agent_output, run_academic_turn


def test_student_context_and_dynamic_instructions() -> None:
    ctx_data = create_default_student_context()
    wrapper = RunContextWrapper(context=ctx_data)

    coord_prompt = coordinator_instructions(wrapper, coordinator_agent)
    study_prompt = study_planner_instructions(wrapper, study_planner_agent)
    res_prompt = research_instructions(wrapper, research_agent)
    quiz_prompt = quiz_instructions(wrapper, quiz_agent)

    assert ctx_data.name in coord_prompt
    assert "CS201" in study_prompt
    assert ctx_data.learning_style in res_prompt
    assert ctx_data.major in quiz_prompt


def test_pydantic_structured_schemas() -> None:
    plan = StudyPlan(
        student_name="Alex Rivera",
        summary="Focus on CS201 first.",
        total_weekly_hours=10.5,
        tasks=[
            StudyTask(
                subject="CS201",
                topic="Graphs",
                duration_minutes=60,
                priority="high",
                study_method="Practice problems",
                recommended_day="Monday",
            )
        ],
        tips=["Use active recall."],
    )
    assert plan.tasks[0].priority == "high"
    assert "Study Plan for Alex Rivera" in format_agent_output(plan)

    quiz = QuizResponse(
        topic="Operating Systems",
        difficulty="easy",
        questions=[
            QuizQuestion(
                question_number=1,
                question="What manages CPU scheduling?",
                options=["A. Kernel", "B. Browser"],
                correct_option="A",
                explanation="The OS kernel schedules CPU threads.",
            )
        ],
    )
    assert quiz.questions[0].correct_option == "A"
    assert isinstance(_serialize_output(quiz), str)


def test_tools_and_custom_error_handler() -> None:
    async def _run() -> None:
        ctx_data = create_default_student_context()

        def make_tool_ctx(tool_name: str, args: str = "{}") -> ToolContext[StudentContext]:
            return ToolContext(
                context=ctx_data,
                tool_name=tool_name,
                tool_call_id=f"call_{tool_name}",
                tool_arguments=args,
            )

        # Call underlying tool functions via on_invoke_tool
        courses_out = await get_student_courses.on_invoke_tool(
            make_tool_ctx("get_student_courses"), "{}"
        )
        assert "CS201" in courses_out

        prio_out = await calculate_study_priority.on_invoke_tool(
            make_tool_ctx("calculate_study_priority"), "{}"
        )
        assert "HIGH" in prio_out or "MEDIUM" in prio_out

        kb_args = json.dumps({"topic": "machine learning"})
        kb_out = await search_academic_knowledge_base.on_invoke_tool(
            make_tool_ctx("search_academic_knowledge_base", kb_args), kb_args
        )
        assert "Machine Learning" in kb_out

        cite_args = json.dumps({"author": "Bishop, C.", "year": 2006, "title": "PRML", "style": "APA"})
        cite_out = await format_academic_citation.on_invoke_tool(
            make_tool_ctx("format_academic_citation", cite_args), cite_args
        )
        assert cite_out == "Bishop, C. (2006). PRML."

        # Verify custom failure_error_function recovers gracefully on invalid DOI
        bad_doi_args = json.dumps({"doi": "invalid-doi"})
        err_out = await fetch_external_paper.on_invoke_tool(
            make_tool_ctx("fetch_external_paper", bad_doi_args), bad_doi_args
        )
        assert "External paper lookup failed" in err_out
        assert "search_academic_knowledge_base" in err_out

        # Direct unit test of error handler
        direct_err = paper_fetch_error_handler(RunContextWrapper(context=ctx_data), ValueError("Bad DOI"))
        assert "ValueError" in direct_err

        # Grade quiz updates context state
        grade_args = json.dumps({
            "topic": "Linear Algebra",
            "student_answers": ["A", "B"],
            "correct_answers": ["A", "C"],
        })
        grade_out = await grade_quiz_answers.on_invoke_tool(
            make_tool_ctx("grade_quiz_answers", grade_args), grade_args
        )
        assert "50.0%" in grade_out
        assert len(ctx_data.quiz_scores) == 1

        past_out = await get_past_quiz_scores.on_invoke_tool(
            make_tool_ctx("get_past_quiz_scores"), "{}"
        )
        assert "Linear Algebra" in past_out

    asyncio.run(_run())


def test_agent_architecture_wiring() -> None:
    # 1. Multiple specialized agents
    names = {
        coordinator_agent.name,
        study_planner_agent.name,
        research_agent.name,
        quiz_agent.name,
        academic_input_safety_agent.name,
        academic_output_safety_agent.name,
    }
    assert len(names) == 6

    # 2. Handoffs on Coordinator
    assert len(coordinator_agent.handoffs) == 3

    # 3. Agent as a tool
    assert any(t.name == "quick_topic_lookup" for t in coordinator_agent.tools)
    assert any(t.name == "get_topic_research_brief" for t in study_planner_agent.tools)
    assert any(t.name == "lookup_quiz_facts" for t in quiz_agent.tools)

    # 4. Guardrails
    assert len(coordinator_agent.input_guardrails) == 1
    assert len(coordinator_agent.output_guardrails) == 1
    assert len(research_agent.output_guardrails) == 1

    # 5. Sensitive HITL tools have needs_approval=True
    assert commit_study_schedule_to_calendar.needs_approval is True
    assert submit_official_progress_report.needs_approval is True

    # 6. Structured outputs configured
    assert study_planner_agent.output_type is StudyPlan
    assert research_agent.output_type is ResearchSummary
    assert quiz_agent.output_type is QuizResponse


def test_sqlite_session_persistence(tmp_path: Path) -> None:
    async def _run() -> None:
        db_file = tmp_path / "test_sessions.db"
        session = SQLiteSession("stu_test", db_file)
        await session.add_items([
            {"role": "user", "content": "Help me study CS201"},
            {"role": "assistant", "content": "Sure!"},
        ])
        items = await session.get_items()
        assert len(items) == 2
        await session.clear_session()
        assert await session.get_items() == []

    asyncio.run(_run())


def test_local_tracing_processor(tmp_path: Path) -> None:
    trace_file = tmp_path / "traces.json"
    processor = LocalAcademicTracingProcessor(log_path=str(trace_file), console_enabled=False)

    @dataclass
    class FakeTrace:
        trace_id: str = "trace_123"
        name: str = "TestWorkflow"
        group_id: str = "STU-1"

    @dataclass
    class FakeSpanData:
        type: str = "function"
        name: str = "get_student_courses"

    @dataclass
    class FakeSpan:
        trace_id: str = "trace_123"
        span_id: str = "span_1"
        parent_id: str | None = None
        started_at: str = "2026-12-11T00:00:00Z"
        ended_at: str = "2026-12-11T00:00:01Z"
        span_data: Any = None
        error: Any = None

    t = FakeTrace()
    s = FakeSpan(span_data=FakeSpanData())
    processor.on_trace_start(t)
    processor.on_span_start(s)
    processor.on_span_end(s)
    processor.on_trace_end(t)
    processor.shutdown()

    assert trace_file.exists()
    data = json.loads(trace_file.read_text(encoding="utf-8"))
    assert data[0]["trace_id"] == "trace_123"
    assert data[0]["spans"][0]["name"] == "get_student_courses"


def test_runner_hitl_and_error_handling() -> None:
    async def _run() -> None:
        ctx = create_default_student_context()

        # Fake interruption & RunState for HITL test
        class FakeInterruption:
            tool_name = "commit_study_schedule_to_calendar"
            arguments = '{"plan_title": "Finals", "total_hours": 10, "summary": "Focus CS201"}'

        class FakeState:
            def __init__(self) -> None:
                self.approved = False
                self.rejected = False

            def approve(self, item: Any) -> None:
                self.approved = True

            def reject(self, item: Any, rejection_message: str | None = None) -> None:
                self.rejected = True

        fake_state = FakeState()

        class FakeInterruptedResult:
            interruptions = [FakeInterruption()]

            def to_state(self) -> FakeState:
                return fake_state

        class FakeCompletedResult:
            interruptions: list[Any] = []
            last_agent = study_planner_agent
            final_output = "Calendar updated!"

        with patch(
            "src.workflows.runner_service.Runner.run",
            new=AsyncMock(side_effect=[FakeInterruptedResult(), FakeCompletedResult()]),
        ):
            async def approve_all(tool: str, args: str) -> bool:
                return True

            turn = await run_academic_turn(
                "Commit my schedule",
                student_ctx=ctx,
                session=None,
                approval_callback=approve_all,
            )
            assert turn.success is True
            assert fake_state.approved is True
            assert turn.approvals_handled[0]["approved"] is True
            assert turn.output_text == "Calendar updated!"

        # Test HITL rejection path
        reject_state = FakeState()

        class FakeRejectInterruptedResult:
            interruptions = [FakeInterruption()]

            def to_state(self) -> FakeState:
                return reject_state

        class FakeRejectedResult:
            interruptions: list[Any] = []
            last_agent = study_planner_agent
            final_output = "Action cancelled."

        with patch(
            "src.workflows.runner_service.Runner.run",
            new=AsyncMock(side_effect=[FakeRejectInterruptedResult(), FakeRejectedResult()]),
        ):
            async def reject_all(tool: str, args: str) -> bool:
                return False

            turn = await run_academic_turn(
                "Commit my schedule",
                student_ctx=ctx,
                session=None,
                approval_callback=reject_all,
            )
            assert turn.success is True
            assert reject_state.rejected is True
            assert turn.approvals_handled[0]["approved"] is False

        # Test MaxTurnsExceeded handling
        with patch(
            "src.workflows.runner_service.Runner.run",
            new=AsyncMock(side_effect=MaxTurnsExceeded("Loop limit hit")),
        ):
            turn = await run_academic_turn("Loop forever", student_ctx=ctx, session=None)
            assert turn.success is False
            assert turn.error_type == "MaxTurnsExceeded"

        # Test ModelBehaviorError handling
        with patch(
            "src.workflows.runner_service.Runner.run",
            new=AsyncMock(side_effect=ModelBehaviorError("Bad JSON")),
        ):
            turn = await run_academic_turn("Bad model output", student_ctx=ctx, session=None)
            assert turn.success is False
            assert turn.error_type == "ModelBehaviorError"

        # Test InputGuardrailTripwireTriggered handling
        trip_exc = InputGuardrailTripwireTriggered(
            InputGuardrailResult(
                guardrail=academic_input_guardrail,
                output=GuardrailFunctionOutput(
                    output_info=SafetyCheckResult(
                        is_safe=False,
                        violation_category="cheating_request",
                        reasoning="Asked to complete an exam.",
                        safe_alternative="Ask for a study guide instead.",
                    ),
                    tripwire_triggered=True,
                ),
            )
        )
        with patch(
            "src.workflows.runner_service.Runner.run",
            new=AsyncMock(side_effect=trip_exc),
        ):
            turn = await run_academic_turn("Cheat on my exam", student_ctx=ctx, session=None)
            assert turn.success is False
            assert turn.error_type == "InputGuardrailTripwireTriggered"
            assert "cheating_request" in turn.output_text
            assert "Ask for a study guide instead." in turn.output_text

        # Test OutputGuardrailTripwireTriggered handling
        out_exc = OutputGuardrailTripwireTriggered(
            OutputGuardrailResult(
                guardrail=academic_output_guardrail,
                agent_output="sk-secret",
                agent=coordinator_agent,
                output=GuardrailFunctionOutput(
                    output_info=SafetyCheckResult(
                        is_safe=False,
                        violation_category="pii_leak",
                        reasoning="Sensitive key found.",
                        safe_alternative="Redacted.",
                    ),
                    tripwire_triggered=True,
                ),
            )
        )
        with patch(
            "src.workflows.runner_service.Runner.run",
            new=AsyncMock(side_effect=out_exc),
        ):
            turn = await run_academic_turn("Show secret", student_ctx=ctx, session=None)
            assert turn.success is False
            assert turn.error_type == "OutputGuardrailTripwireTriggered"

    asyncio.run(_run())
