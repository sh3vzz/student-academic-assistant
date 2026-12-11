"""Study planning tools using @function_tool and Human-in-the-Loop (needs_approval=True).

Demonstrates:
- Concept 3: Tools (@function_tool)
- Concept 6: Context access via RunContextWrapper[StudentContext]
- Concept 9: Human-in-the-Loop (needs_approval=True on sensitive calendar mutation)
"""

from __future__ import annotations

from datetime import date
from typing import Any

from agents import RunContextWrapper, function_tool

from src.context.student_context import StudentContext


def _grade_risk_bonus(grade: str) -> int:
    """Assign higher urgency to lower current grades."""
    normalized = grade.strip().upper()
    mapping = {
        "A": 0,
        "A-": 1,
        "B+": 2,
        "B": 3,
        "B-": 4,
        "C+": 5,
        "C": 6,
        "C-": 7,
        "D": 8,
        "F": 10,
    }
    return mapping.get(normalized, 3)


@function_tool
def get_student_courses(ctx: RunContextWrapper[StudentContext]) -> str:
    """Retrieve the student's enrolled courses, current grades, difficulty, and exam dates."""
    courses = ctx.context.courses
    if not courses:
        return "No courses are currently enrolled for this student."

    lines = [f"Enrolled courses for {ctx.context.name} ({ctx.context.student_id}):"]
    for c in courses:
        lines.append(
            f"- {c.code}: {c.name} | Credits: {c.credits} | "
            f"Current Grade: {c.current_grade} | Difficulty: {c.difficulty}/5 | Exam: {c.exam_date}"
        )
    return "\n".join(lines)


@function_tool
def calculate_study_priority(ctx: RunContextWrapper[StudentContext]) -> str:
    """Rank the student's courses by urgency using exam proximity, difficulty, and current grade."""
    courses = ctx.context.courses
    if not courses:
        return "No courses found to prioritize."

    today = date.today()
    scored: list[tuple[float, str]] = []

    for c in courses:
        try:
            exam_dt = date.fromisoformat(c.exam_date)
            days_left = max((exam_dt - today).days, 1)
        except ValueError:
            days_left = 14

        urgency = round(
            (c.difficulty * 2.0) + _grade_risk_bonus(c.current_grade) + (30.0 / days_left),
            2,
        )
        priority_label = "HIGH" if urgency >= 14 else ("MEDIUM" if urgency >= 9 else "LOW")
        scored.append(
            (
                urgency,
                f"- [{priority_label}] {c.code} ({c.name}) -> score={urgency} "
                f"(exam in {days_left} days, grade={c.current_grade}, difficulty={c.difficulty}/5)",
            )
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    header = (
        f"Study priority ranking for {ctx.context.name} "
        f"(capacity: {ctx.context.study_hours_per_day} hrs/day):"
    )
    return "\n".join([header] + [line for _, line in scored])


@function_tool(needs_approval=True)
def commit_study_schedule_to_calendar(
    ctx: RunContextWrapper[StudentContext],
    plan_title: str,
    total_hours: float,
    summary: str,
) -> str:
    """Save and commit a study schedule to the student's official calendar.

    This is a sensitive action that modifies the student's calendar state,
    so `needs_approval=True` pauses execution for Human-in-the-Loop approval.
    """
    entry: dict[str, Any] = {
        "plan_title": plan_title,
        "total_hours": total_hours,
        "summary": summary,
        "saved_on": date.today().isoformat(),
    }
    ctx.context.saved_schedules.append(entry)
    return (
        f"Approved & committed '{plan_title}' ({total_hours} hrs) to "
        f"{ctx.context.name}'s study calendar. Total saved plans: {len(ctx.context.saved_schedules)}."
    )
