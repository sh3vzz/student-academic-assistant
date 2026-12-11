"""Quiz Agent definition.

Demonstrates:
- Concept 1: Basic Agents
- Concept 3: Tools (@function_tool)
- Concept 4: Agent as a Tool (`research_agent.as_tool(...)`)
- Concept 5: Output Guardrail
- Concept 6: Dynamic instructions via StudentContext
- Concept 8: Structured Outputs (`QuizResponse`)
- Concept 9: Human-in-the-Loop (`submit_official_progress_report`)
"""

from __future__ import annotations

from agents import Agent

from src.agents_system.research_agent import research_agent
from src.config import load_settings
from src.context.student_context import StudentContext, quiz_instructions
from src.guardrails.academic_guardrails import academic_output_guardrail
from src.models.schemas import QuizResponse
from src.tools.quiz_tools import (
    get_past_quiz_scores,
    grade_quiz_answers,
    submit_official_progress_report,
)

_settings = load_settings()

# Concept 4: Agent as a Tool — Quiz Agent verifies facts with Research Agent while staying in control.
quiz_fact_lookup_tool = research_agent.as_tool(
    tool_name="lookup_quiz_facts",
    tool_description="Verify academic definitions and key facts with the Research Agent before generating quiz questions.",
)

quiz_agent: Agent[StudentContext] = Agent[StudentContext](
    name="Quiz Agent",
    handoff_description=(
        "Specialist for generating practice quizzes, grading student answers, "
        "reviewing past scores, and submitting advisor progress reports."
    ),
    model=_settings.openai_model,
    instructions=quiz_instructions,
    tools=[
        grade_quiz_answers,
        get_past_quiz_scores,
        submit_official_progress_report,
        quiz_fact_lookup_tool,
    ],
    output_type=QuizResponse,
    output_guardrails=[academic_output_guardrail],
)
