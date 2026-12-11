"""Async workflow runner with Sessions, Human-in-the-Loop, Tracing, and Error Handling.

Demonstrates:
- Concept 7: Sessions (`SQLiteSession` persistence across turns)
- Concept 9: Human-in-the-Loop (`result.interruptions`, `result.to_state()`, `state.approve()`, `state.reject()`)
- Concept 10: Error Handling (catching guardrail tripwires, MaxTurnsExceeded, ModelBehaviorError, UserError, AgentsException, API errors)
- Concept 11: Tracing (`trace()`, `custom_span()`, `gen_trace_id()`)
- Concept 12: Async Execution (`await Runner.run(...)`)
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

from agents import (
    Agent,
    Runner,
    SQLiteSession,
    custom_span,
    gen_trace_id,
    trace,
)
from agents.exceptions import (
    AgentsException,
    InputGuardrailTripwireTriggered,
    MaxTurnsExceeded,
    ModelBehaviorError,
    OutputGuardrailTripwireTriggered,
    UserError,
)
from openai import APIConnectionError, AuthenticationError, OpenAIError, RateLimitError
from pydantic import BaseModel

from src.agents_system.coordinator import coordinator_agent
from src.context.student_context import StudentContext
from src.models.schemas import QuizResponse, ResearchSummary, SafetyCheckResult, StudyPlan


ApprovalCallback = Callable[[str, str], Awaitable[bool]]


@dataclass
class TurnResult:
    """Normalized result of running one user turn through the multi-agent system."""

    success: bool
    output_text: str
    structured_output: Any = None
    last_agent_name: str = ""
    trace_id: str = ""
    error_type: str | None = None
    approvals_handled: list[dict[str, Any]] = field(default_factory=list)


def create_session(session_id: str, db_path: str = "data/student_sessions.db") -> SQLiteSession:
    """Create a persistent SQLiteSession, ensuring its parent directory exists."""
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    return SQLiteSession(session_id=session_id, db_path=db_path)


def _extract_interruption_details(item: Any) -> tuple[str, str]:
    """Safely extract (tool_name, arguments_str) from a ToolApprovalItem."""
    raw = getattr(item, "raw_item", None)
    tool_name = (
        getattr(item, "tool_name", None)
        or getattr(item, "name", None)
        or getattr(raw, "name", None)
        or "unknown_tool"
    )
    args = getattr(item, "arguments", None) or getattr(raw, "arguments", None) or "{}"
    if not isinstance(args, str):
        args = json.dumps(args, default=str)
    return str(tool_name), args


def format_agent_output(output: Any) -> str:
    """Format Pydantic structured outputs or plain text into clean terminal output."""
    if isinstance(output, StudyPlan):
        lines = [
            f"Study Plan for {output.student_name} ({output.total_weekly_hours} hrs/week)",
            f"Strategy: {output.summary}",
            "Scheduled Tasks:",
        ]
        for task in output.tasks:
            lines.append(
                f"  - [{task.priority.upper()}] {task.recommended_day}: {task.subject} - "
                f"{task.topic} ({task.duration_minutes}m via {task.study_method})"
            )
        if output.tips:
            lines.append("Tips: " + " | ".join(output.tips))
        return "\n".join(lines)

    if isinstance(output, ResearchSummary):
        lines = [
            f"Research Summary: {output.topic} (Level: {output.difficulty_level})",
            f"Overview: {output.overview}",
        ]
        if output.key_concepts:
            lines.append("Key Concepts: " + ", ".join(output.key_concepts))
        if output.sources:
            lines.append("Sources:")
            for src in output.sources:
                lines.append(f"  - {src.title}: {src.citation} ({src.key_takeaway})")
        if output.further_reading:
            lines.append("Further Reading: " + ", ".join(output.further_reading))
        return "\n".join(lines)

    if isinstance(output, QuizResponse):
        lines = [f"Quiz ({output.difficulty}): {output.topic}"]
        for q in output.questions:
            lines.append(f"  Q{q.question_number}. {q.question}")
            for opt in q.options:
                lines.append(f"     {opt}")
            lines.append(f"     Answer: {q.correct_option} | {q.explanation}")
        if output.score_percentage is not None:
            lines.append(f"Score: {output.score_percentage}%")
        if output.evaluation_feedback:
            lines.append(f"Evaluation Feedback: {output.evaluation_feedback}")
        return "\n".join(lines)

    if isinstance(output, BaseModel):
        return output.model_dump_json(indent=2)

    return str(output)


async def _default_cli_approval(tool_name: str, arguments: str) -> bool:
    """Default interactive terminal prompt for Human-in-the-Loop approvals."""
    print("\n" + "=" * 60)
    print("HUMAN-IN-THE-LOOP APPROVAL REQUIRED")
    print(f"Sensitive Tool : {tool_name}")
    print(f"Arguments      : {arguments}")
    print("=" * 60)
    choice = input("Approve this action? [y/n]: ").strip().lower()
    return choice in {"y", "yes"}


def _format_guardrail_message(prefix: str, exc: Exception) -> str:
    guardrail_result = getattr(exc, "guardrail_result", None)
    output = getattr(guardrail_result, "output", None)
    info = getattr(output, "output_info", None)
    if isinstance(info, SafetyCheckResult):
        alt = f"\nSafe alternative: {info.safe_alternative}" if info.safe_alternative else ""
        return (
            f"{prefix} [{info.violation_category}]: {info.reasoning}{alt}"
        )
    return f"{prefix}: Request blocked by academic safety policy."


async def run_academic_turn(
    user_message: str,
    student_ctx: StudentContext,
    session: SQLiteSession | None,
    starting_agent: Agent[StudentContext] = coordinator_agent,
    approval_callback: ApprovalCallback | None = None,
    max_turns: int = 10,
) -> TurnResult:
    """Execute one asynchronous conversation turn with tracing, HITL, and error handling."""
    trace_id = gen_trace_id()
    approver = approval_callback or _default_cli_approval
    approvals_handled: list[dict[str, Any]] = []

    try:
        with trace(
            workflow_name="Student Academic Assistant",
            trace_id=trace_id,
            group_id=student_ctx.student_id,
        ):
            with custom_span(
                "academic_turn",
                {"student_id": student_ctx.student_id, "starting_agent": starting_agent.name},
            ) as span:
                result = await Runner.run(
                    starting_agent,
                    user_message,
                    context=student_ctx,
                    session=session,
                    max_turns=max_turns,
                )

                # Concept 9: Human-in-the-Loop pause-and-resume loop
                while getattr(result, "interruptions", None):
                    state = result.to_state()
                    for item in result.interruptions:
                        tool_name, args_str = _extract_interruption_details(item)
                        approved = await approver(tool_name, args_str)
                        approvals_handled.append(
                            {"tool": tool_name, "arguments": args_str, "approved": approved}
                        )
                        if approved:
                            state.approve(item)
                        else:
                            state.reject(
                                item,
                                rejection_message=(
                                    f"Student declined approval for '{tool_name}'. "
                                    "Explain that the action was cancelled at the student's request."
                                ),
                            )

                    result = await Runner.run(
                        starting_agent,
                        state,
                        context=student_ctx,
                        session=session,
                        max_turns=max_turns,
                    )

                final_agent = getattr(result, "last_agent", starting_agent)
                last_agent_name = getattr(final_agent, "name", starting_agent.name)
                formatted = format_agent_output(result.final_output)
                span.span_data.data["last_agent"] = last_agent_name
                return TurnResult(
                    success=True,
                    output_text=formatted,
                    structured_output=result.final_output,
                    last_agent_name=last_agent_name,
                    trace_id=trace_id,
                    approvals_handled=approvals_handled,
                )

    except InputGuardrailTripwireTriggered as exc:
        return TurnResult(
            success=False,
            output_text=_format_guardrail_message(
                "Academic Input Guardrail Triggered", exc
            ),
            trace_id=trace_id,
            error_type="InputGuardrailTripwireTriggered",
            approvals_handled=approvals_handled,
        )
    except OutputGuardrailTripwireTriggered as exc:
        return TurnResult(
            success=False,
            output_text=_format_guardrail_message(
                "Academic Output Guardrail Triggered", exc
            ),
            trace_id=trace_id,
            error_type="OutputGuardrailTripwireTriggered",
            approvals_handled=approvals_handled,
        )
    except MaxTurnsExceeded as exc:
        return TurnResult(
            success=False,
            output_text=(
                f"Agent exceeded maximum turns ({max_turns}) without finishing: {exc}. "
                "Try breaking your request into smaller steps."
            ),
            trace_id=trace_id,
            error_type="MaxTurnsExceeded",
            approvals_handled=approvals_handled,
        )
    except ModelBehaviorError as exc:
        return TurnResult(
            success=False,
            output_text=(
                f"Model produced an unexpected tool/handoff or output format: {exc}"
            ),
            trace_id=trace_id,
            error_type="ModelBehaviorError",
            approvals_handled=approvals_handled,
        )
    except UserError as exc:
        return TurnResult(
            success=False,
            output_text=f"SDK configuration or handoff error: {exc}",
            trace_id=trace_id,
            error_type="UserError",
            approvals_handled=approvals_handled,
        )
    except AgentsException as exc:
        return TurnResult(
            success=False,
            output_text=f"Agent execution failed: {exc}",
            trace_id=trace_id,
            error_type="AgentsException",
            approvals_handled=approvals_handled,
        )
    except AuthenticationError:
        return TurnResult(
            success=False,
            output_text="OpenAI authentication failed. Check OPENAI_API_KEY in your .env file.",
            trace_id=trace_id,
            error_type="AuthenticationError",
            approvals_handled=approvals_handled,
        )
    except (RateLimitError, APIConnectionError, OpenAIError) as exc:
        return TurnResult(
            success=False,
            output_text=f"OpenAI API error ({type(exc).__name__}): {exc}",
            trace_id=trace_id,
            error_type=type(exc).__name__,
            approvals_handled=approvals_handled,
        )
    except Exception as exc:
        return TurnResult(
            success=False,
            output_text=f"Unexpected error ({type(exc).__name__}): {exc}",
            trace_id=trace_id,
            error_type=type(exc).__name__,
            approvals_handled=approvals_handled,
        )
