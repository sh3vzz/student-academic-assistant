"""Student context dataclass and dynamic instruction builders.

Demonstrates OpenAI Agents SDK Concept 6: Context Management.
`StudentContext` is passed locally via `Runner.run(..., context=student_ctx)`
and injected into dynamic instruction functions and `@function_tool` handlers
via `RunContextWrapper[StudentContext]`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from agents import Agent, RunContextWrapper


@dataclass
class CourseInfo:
    """Represents one enrolled course and upcoming exam metadata."""

    code: str
    name: str
    credits: int
    current_grade: str
    difficulty: int  # 1 (easy) to 5 (very hard)
    exam_date: str  # ISO date YYYY-MM-DD


@dataclass
class StudentContext:
    """Local runtime state for a student across agent turns, tools, and handoffs."""

    student_id: str
    name: str
    major: str
    academic_level: str
    learning_style: str
    study_hours_per_day: float
    courses: list[CourseInfo] = field(default_factory=list)
    handoff_history: list[str] = field(default_factory=list)
    saved_schedules: list[dict[str, Any]] = field(default_factory=list)
    quiz_scores: list[dict[str, Any]] = field(default_factory=list)
    submitted_reports: list[dict[str, Any]] = field(default_factory=list)


def create_default_student_context() -> StudentContext:
    """Create a realistic default student profile for interactive & demo runs."""
    return StudentContext(
        student_id="STU-2026-042",
        name="Alex Rivera",
        major="Computer Science",
        academic_level="Sophomore (Year 2)",
        learning_style="Visual diagrams, step-by-step examples, and short practice quizzes",
        study_hours_per_day=3.5,
        courses=[
            CourseInfo(
                code="CS201",
                name="Data Structures and Algorithms",
                credits=4,
                current_grade="B-",
                difficulty=5,
                exam_date="2026-12-18",
            ),
            CourseInfo(
                code="CS240",
                name="Operating Systems",
                credits=3,
                current_grade="C+",
                difficulty=4,
                exam_date="2026-12-20",
            ),
            CourseInfo(
                code="MATH210",
                name="Linear Algebra",
                credits=3,
                current_grade="B+",
                difficulty=3,
                exam_date="2026-12-23",
            ),
            CourseInfo(
                code="CS260",
                name="Introduction to Machine Learning",
                credits=3,
                current_grade="A-",
                difficulty=4,
                exam_date="2026-12-27",
            ),
        ],
    )


def _format_courses_brief(ctx: StudentContext) -> str:
    if not ctx.courses:
        return "No enrolled courses listed."
    lines = []
    for course in ctx.courses:
        lines.append(
            f"- {course.code} ({course.name}): grade={course.current_grade}, "
            f"difficulty={course.difficulty}/5, exam={course.exam_date}"
        )
    return "\n".join(lines)


def _format_recent_quizzes(ctx: StudentContext) -> str:
    if not ctx.quiz_scores:
        return "No quizzes completed yet in this session."
    recent = ctx.quiz_scores[-3:]
    return "; ".join(
        f"{q.get('topic', 'Unknown')}: {q.get('score_percentage', 0)}%"
        for q in recent
    )


def coordinator_instructions(
    ctx: RunContextWrapper[StudentContext], agent: Agent[StudentContext]
) -> str:
    """Dynamic instructions for the Main Coordinator Agent."""
    s = ctx.context
    recent_handoffs = ", ".join(s.handoff_history[-5:]) if s.handoff_history else "None yet"
    return (
        f"You are the {agent.name} for {s.name} ({s.academic_level}, Major: {s.major}).\n"
        f"Student's preferred learning style: {s.learning_style}.\n"
        f"Daily available study time: {s.study_hours_per_day} hours/day.\n"
        f"Recent handoff history: {recent_handoffs}.\n\n"
        "Your responsibilities:\n"
        "1. Understand what the student wants and route deep tasks to the right specialist via handoffs:\n"
        "   - Study schedules, exam prioritization, calendar saving -> hand off to Study Planner Agent.\n"
        "   - Topic explanations, academic research, citations, paper lookups -> hand off to Research Agent.\n"
        "   - Practice quizzes, grading answers, progress reports -> hand off to Quiz Agent.\n"
        "2. For a very quick factual lookup while staying in control, you may call the `quick_topic_lookup` tool.\n"
        "3. Never help with cheating, completing graded exams, or academic dishonesty.\n"
        "4. Keep responses encouraging, clear, and tailored to the student's profile."
    )


def study_planner_instructions(
    ctx: RunContextWrapper[StudentContext], agent: Agent[StudentContext]
) -> str:
    """Dynamic instructions for the Study Planner Agent."""
    s = ctx.context
    courses_text = _format_courses_brief(s)
    return (
        f"You are the {agent.name} helping {s.name} ({s.major}, {s.academic_level}).\n"
        f"Available study capacity: {s.study_hours_per_day} hours per day.\n"
        f"Preferred learning style: {s.learning_style}.\n"
        f"Enrolled courses:\n{courses_text}\n\n"
        "Your responsibilities:\n"
        "1. Always inspect the student's courses and priorities using `get_student_courses` and "
        "`calculate_study_priority` before building a plan.\n"
        "2. If a topic needs background context, consult `get_topic_research_brief` (Research Agent as a tool).\n"
        "3. Only call `commit_study_schedule_to_calendar` when the student explicitly asks to save/commit "
        "their schedule to the calendar (this triggers Human-in-the-Loop approval).\n"
        "4. Return a well-structured `StudyPlan` response."
    )


def research_instructions(
    ctx: RunContextWrapper[StudentContext], agent: Agent[StudentContext]
) -> str:
    """Dynamic instructions for the Research Agent."""
    s = ctx.context
    return (
        f"You are the {agent.name} assisting {s.name} ({s.major}, {s.academic_level}).\n"
        f"Adapt your explanation to their learning style: {s.learning_style}.\n\n"
        "Your responsibilities:\n"
        "1. Search the local academic knowledge base with `search_academic_knowledge_base`.\n"
        "2. Format citations using `format_academic_citation` when citing sources.\n"
        "3. If asked to fetch a DOI paper, call `fetch_external_paper`. If a DOI fails validation or lookup, "
        "read the tool error message carefully and fall back to `search_academic_knowledge_base` instead of failing.\n"
        "4. Always explain concepts clearly so the student learns—never write assignments for them to submit as their own.\n"
        "5. Return a complete `ResearchSummary` structured output."
    )


def quiz_instructions(
    ctx: RunContextWrapper[StudentContext], agent: Agent[StudentContext]
) -> str:
    """Dynamic instructions for the Quiz Agent."""
    s = ctx.context
    recent_quizzes = _format_recent_quizzes(s)
    return (
        f"You are the {agent.name} coaching {s.name} ({s.major}, {s.academic_level}).\n"
        f"Preferred learning style: {s.learning_style}.\n"
        f"Recent quiz performance: {recent_quizzes}.\n\n"
        "Your responsibilities:\n"
        "1. Use `lookup_quiz_facts` (Research Agent as a tool) to ensure questions and explanations are accurate.\n"
        "2. When generating a practice quiz, provide clear multiple-choice questions and explanations.\n"
        "3. When evaluating student answers, call `grade_quiz_answers` so the score is recorded in context.\n"
        "4. Use `get_past_quiz_scores` when the student asks about their quiz history.\n"
        "5. Only call `submit_official_progress_report` if the student explicitly asks to send an official report "
        "to an advisor or professor (this requires Human-in-the-Loop approval).\n"
        "6. Return a structured `QuizResponse`."
    )
