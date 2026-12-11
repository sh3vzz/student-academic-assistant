"""Context management and dynamic instruction builders."""

from src.context.student_context import (
    CourseInfo,
    StudentContext,
    coordinator_instructions,
    create_default_student_context,
    quiz_instructions,
    research_instructions,
    study_planner_instructions,
)

__all__ = [
    "CourseInfo",
    "StudentContext",
    "create_default_student_context",
    "coordinator_instructions",
    "study_planner_instructions",
    "research_instructions",
    "quiz_instructions",
]
