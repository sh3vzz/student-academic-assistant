"""Research Agent definition.

Demonstrates:
- Concept 1: Basic Agents (distinct name, dynamic instructions, responsibility)
- Concept 3: Tools (@function_tool)
- Concept 5: Output Guardrail
- Concept 6: Dynamic instructions via StudentContext
- Concept 8: Structured Outputs (`ResearchSummary`)
- Concept 10: Tool error handling (`fetch_external_paper` with `failure_error_function`)
"""

from __future__ import annotations

from agents import Agent

from src.config import load_settings
from src.context.student_context import StudentContext, research_instructions
from src.guardrails.academic_guardrails import academic_output_guardrail
from src.models.schemas import ResearchSummary
from src.tools.research_tools import (
    fetch_external_paper,
    format_academic_citation,
    search_academic_knowledge_base,
)

_settings = load_settings()

research_agent: Agent[StudentContext] = Agent[StudentContext](
    name="Research Agent",
    handoff_description=(
        "Specialist for academic research, explaining complex concepts clearly, "
        "looking up papers/DOIs, and formatting citations."
    ),
    model=_settings.openai_model,
    instructions=research_instructions,
    tools=[
        search_academic_knowledge_base,
        format_academic_citation,
        fetch_external_paper,
    ],
    output_type=ResearchSummary,
    output_guardrails=[academic_output_guardrail],
)
