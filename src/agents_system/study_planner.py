"""Study Planner Agent definition.

Demonstrates:
- Concept 1: Basic Agents
- Concept 3: Tools (@function_tool)
- Concept 4: Agent as a Tool (`research_agent.as_tool(...)`)
- Concept 5: Output Guardrail
- Concept 6: Dynamic instructions via StudentContext
- Concept 8: Structured Outputs (`StudyPlan`)
- Concept 9: Human-in-the-Loop (`commit_study_schedule_to_calendar`)
"""

from __future__ import annotations

from agents import Agent

from src.agents_system.research_agent import research_agent
from src.config import load_settings
from src.context.student_context import StudentContext, study_planner_instructions
from src.guardrails.academic_guardrails import academic_output_guardrail
from src.models.schemas import StudyPlan
from src.tools.study_tools import (
    calculate_study_priority,
    commit_study_schedule_to_calendar,
    get_student_courses,
)

_settings = load_settings()

# Concept 4: Agent as a Tool — Study Planner can consult Research Agent without handing off control.
research_brief_tool = research_agent.as_tool(
    tool_name="get_topic_research_brief",
    tool_description=(
        "Consult the Research Agent for a quick academic summary of a topic "
        "before scheduling study blocks."
    ),
)

study_planner_agent: Agent[StudentContext] = Agent[StudentContext](
    name="Study Planner Agent",
    handoff_description=(
        "Specialist for prioritizing courses, creating weekly study schedules, "
        "and saving approved plans to the student's calendar."
    ),
    model=_settings.openai_model,
    instructions=study_planner_instructions,
    tools=[
        get_student_courses,
        calculate_study_priority,
        commit_study_schedule_to_calendar,
        research_brief_tool,
    ],
    output_type=StudyPlan,
    output_guardrails=[academic_output_guardrail],
)
