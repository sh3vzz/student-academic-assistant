"""Main Coordinator Agent with Handoffs, Agent-as-Tool, and Guardrails.

Demonstrates:
- Concept 1: Basic Agents
- Concept 2: Agent Handoffs (`handoff(..., on_handoff=..., input_type=HandoffReason)`)
- Concept 4: Agent as a Tool (`quick_topic_lookup`)
- Concept 5: Input & Output Guardrails
- Concept 6: Context Management (`coordinator_instructions` + `handoff_history` updates)
- Concept 10: Defensive error handling in `on_handoff` callbacks
"""

from __future__ import annotations

from agents import Agent, RunContextWrapper, handoff

from src.agents_system.quiz_agent import quiz_agent
from src.agents_system.research_agent import research_agent
from src.agents_system.study_planner import study_planner_agent
from src.config import load_settings
from src.context.student_context import StudentContext, coordinator_instructions
from src.guardrails.academic_guardrails import (
    academic_input_guardrail,
    academic_output_guardrail,
)
from src.models.schemas import HandoffReason

_settings = load_settings()


def _record_handoff(
    ctx: RunContextWrapper[StudentContext],
    target_name: str,
    input_data: HandoffReason,
) -> None:
    """Safely record handoff metadata into StudentContext."""
    try:
        if ctx and ctx.context is not None:
            entry = f"{target_name}: {input_data.student_goal} ({input_data.reason})"
            ctx.context.handoff_history.append(entry)
    except Exception as exc:
        # Never allow logging failure to crash a valid handoff.
        print(f"[Handoff Warning] Could not record handoff metadata: {exc}")


async def on_handoff_to_study_planner(
    ctx: RunContextWrapper[StudentContext], input_data: HandoffReason
) -> None:
    """Lifecycle hook executed when Coordinator hands off to Study Planner Agent."""
    _record_handoff(ctx, "Study Planner Agent", input_data)


async def on_handoff_to_research(
    ctx: RunContextWrapper[StudentContext], input_data: HandoffReason
) -> None:
    """Lifecycle hook executed when Coordinator hands off to Research Agent."""
    _record_handoff(ctx, "Research Agent", input_data)


async def on_handoff_to_quiz(
    ctx: RunContextWrapper[StudentContext], input_data: HandoffReason
) -> None:
    """Lifecycle hook executed when Coordinator hands off to Quiz Agent."""
    _record_handoff(ctx, "Quiz Agent", input_data)


coordinator_quick_research_tool = research_agent.as_tool(
    tool_name="quick_topic_lookup",
    tool_description=(
        "Use for a quick definition or brief fact lookup without transferring full "
        "conversation control to the Research Agent."
    ),
)

coordinator_agent: Agent[StudentContext] = Agent[StudentContext](
    name="Main Coordinator Agent",
    model=_settings.openai_model,
    instructions=coordinator_instructions,
    tools=[coordinator_quick_research_tool],
    handoffs=[
        handoff(
            agent=study_planner_agent,
            on_handoff=on_handoff_to_study_planner,
            input_type=HandoffReason,
            tool_description_override=(
                "Hand off to the Study Planner Agent to prioritize courses, create study schedules, "
                "or commit schedules to the student's calendar."
            ),
        ),
        handoff(
            agent=research_agent,
            on_handoff=on_handoff_to_research,
            input_type=HandoffReason,
            tool_description_override=(
                "Hand off to the Research Agent for deep topic explanations, citations, "
                "or academic paper lookups."
            ),
        ),
        handoff(
            agent=quiz_agent,
            on_handoff=on_handoff_to_quiz,
            input_type=HandoffReason,
            tool_description_override=(
                "Hand off to the Quiz Agent to generate practice quizzes, grade answers, "
                "review scores, or send progress reports."
            ),
        ),
    ],
    input_guardrails=[academic_input_guardrail],
    output_guardrails=[academic_output_guardrail],
)
