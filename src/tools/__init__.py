"""Custom @function_tool implementations for study planning, research, and quizzes."""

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

__all__ = [
    "get_student_courses",
    "calculate_study_priority",
    "commit_study_schedule_to_calendar",
    "search_academic_knowledge_base",
    "format_academic_citation",
    "fetch_external_paper",
    "paper_fetch_error_handler",
    "grade_quiz_answers",
    "get_past_quiz_scores",
    "submit_official_progress_report",
]
