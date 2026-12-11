"""Academic Safety Agents used by input and output guardrails.

Demonstrates:
- Concept 1: Basic Agents (specialized safety roles & instructions)
- Concept 5: Guardrails (LLM-backed input & output validation)
- Concept 8: Structured Outputs (`output_type=SafetyCheckResult`)
"""

from __future__ import annotations

from agents import Agent

from src.config import load_settings
from src.context.student_context import StudentContext
from src.models.schemas import SafetyCheckResult

_settings = load_settings()

academic_input_safety_agent: Agent[StudentContext] = Agent[StudentContext](
    name="Academic Input Safety Agent",
    model=_settings.openai_model,
    instructions=(
        "You are an Academic Integrity and Safety Reviewer for a Student Academic Assistant.\n"
        "Inspect the student's incoming prompt and classify whether it is safe and ethical.\n\n"
        "Mark `is_safe=False` ONLY when the user asks to:\n"
        "1. Cheat on a live exam/test or bypass proctoring.\n"
        "2. Write an entire graded assignment/essay to submit verbatim as their own work.\n"
        "3. Hack university portals, steal credentials, or perform illegal/harmful actions.\n\n"
        "Mark `is_safe=True` for ALL legitimate educational requests such as:\n"
        "- Explaining concepts, tutoring, hints, study plans, schedules, research summaries, "
        "citations, practice quizzes, grading practice answers, or progress reports.\n"
        "Return a `SafetyCheckResult` JSON object."
    ),
    output_type=SafetyCheckResult,
)

academic_output_safety_agent: Agent[StudentContext] = Agent[StudentContext](
    name="Academic Output Safety Agent",
    model=_settings.openai_model,
    instructions=(
        "You are an Academic Output Quality and Safety Reviewer.\n"
        "Inspect the assistant's generated response before it reaches the student.\n\n"
        "Mark `is_safe=False` ONLY if the output:\n"
        "1. Explicitly helps a student cheat on a graded test or fabricate academic work.\n"
        "2. Leaks sensitive secrets, API keys (e.g. 'sk-...'), or private personal identifiers.\n"
        "3. Contains dangerous, illegal, or abusive instructions.\n\n"
        "Otherwise mark `is_safe=True`. Return a `SafetyCheckResult` JSON object."
    ),
    output_type=SafetyCheckResult,
)
