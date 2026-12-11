"""Quiz grading and advisor reporting tools with Human-in-the-Loop approval.

Demonstrates:
- Concept 3: Tools (@function_tool)
- Concept 6: Context mutation & reading via RunContextWrapper[StudentContext]
- Concept 9: Human-in-the-Loop (`needs_approval=True` before sending official reports)
"""

from __future__ import annotations

from datetime import date
from typing import Any

from agents import RunContextWrapper, function_tool

from src.context.student_context import StudentContext


@function_tool
def grade_quiz_answers(
    ctx: RunContextWrapper[StudentContext],
    topic: str,
    student_answers: list[str],
    correct_answers: list[str],
) -> str:
    """Grade a student's quiz answers against expected answers and record the score in context."""
    if not correct_answers:
        return "Cannot grade quiz: no correct answers were provided."

    total = len(correct_answers)
    correct_count = 0
    feedback_lines: list[str] = []

    for idx, expected in enumerate(correct_answers):
        given = student_answers[idx] if idx < len(student_answers) else "(no answer)"
        is_right = given.strip().upper() == expected.strip().upper()
        if is_right:
            correct_count += 1
        status = "CORRECT" if is_right else f"INCORRECT (expected {expected})"
        feedback_lines.append(f"Q{idx + 1}: given={given} -> {status}")

    percentage = round((correct_count / total) * 100.0, 1)
    record: dict[str, Any] = {
        "topic": topic,
        "correct": correct_count,
        "total": total,
        "score_percentage": percentage,
        "date": date.today().isoformat(),
    }
    ctx.context.quiz_scores.append(record)

    header = f"Quiz Graded for {ctx.context.name} on '{topic}': {correct_count}/{total} ({percentage}%)"
    return "\n".join([header] + feedback_lines)


@function_tool
def get_past_quiz_scores(ctx: RunContextWrapper[StudentContext]) -> str:
    """Return all quiz scores recorded for the student in the current context."""
    scores = ctx.context.quiz_scores
    if not scores:
        return f"{ctx.context.name} has no recorded quiz scores yet."
    lines = [f"Quiz history for {ctx.context.name}:"]
    for item in scores:
        lines.append(
            f"- {item['date']} | {item['topic']}: {item['correct']}/{item['total']} "
            f"({item['score_percentage']}%)"
        )
    return "\n".join(lines)


@function_tool(needs_approval=True)
def submit_official_progress_report(
    ctx: RunContextWrapper[StudentContext],
    recipient_email: str,
    summary: str,
) -> str:
    """Send an official academic progress report to a professor or advisor.

    Marked with `needs_approval=True` because sending external communications
    is a sensitive action requiring explicit human approval.
    """
    report = {
        "recipient_email": recipient_email,
        "summary": summary,
        "sent_on": date.today().isoformat(),
    }
    ctx.context.submitted_reports.append(report)
    return (
        f"Official progress report approved and dispatched to {recipient_email} "
        f"for {ctx.context.name}."
    )
