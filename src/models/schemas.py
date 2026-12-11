"""Pydantic models enforcing Structured Outputs across the multi-agent system.

Demonstrates OpenAI Agents SDK Concept 8: Structured Outputs.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class StudyTask(BaseModel):
    """A single scheduled study block inside a student's study plan."""

    subject: str = Field(description="Course code or subject name, e.g., CS201 Data Structures")
    topic: str = Field(description="Specific topic to study during this block")
    duration_minutes: int = Field(ge=15, le=240, description="Duration of the block in minutes")
    priority: Literal["high", "medium", "low"] = Field(description="Urgency and importance level")
    study_method: str = Field(description="Recommended active learning technique")
    recommended_day: str = Field(description="Day of the week or date for this task")


class StudyPlan(BaseModel):
    """Structured output returned by the Study Planner Agent."""

    student_name: str = Field(description="Name of the student")
    summary: str = Field(description="High-level prioritization strategy")
    total_weekly_hours: float = Field(ge=0.0, description="Total study hours scheduled")
    tasks: list[StudyTask] = Field(default_factory=list, description="Ordered list of study tasks")
    tips: list[str] = Field(default_factory=list, description="Actionable study tips")


class ResearchSource(BaseModel):
    """Reference item included in a research summary."""

    title: str = Field(description="Title of the paper, textbook, or reference")
    citation: str = Field(description="Formatted academic citation")
    key_takeaway: str = Field(description="Main insight from this source")


class ResearchSummary(BaseModel):
    """Structured output returned by the Research Agent."""

    topic: str = Field(description="Academic topic researched")
    difficulty_level: Literal["beginner", "intermediate", "advanced"] = Field(
        description="Target comprehension level"
    )
    overview: str = Field(description="Clear, student-friendly explanation of the topic")
    key_concepts: list[str] = Field(default_factory=list, description="Core concepts to master")
    sources: list[ResearchSource] = Field(default_factory=list, description="Academic references")
    further_reading: list[str] = Field(default_factory=list, description="Suggested next topics")


class QuizQuestion(BaseModel):
    """A single practice quiz question."""

    question_number: int = Field(ge=1, description="1-based question index")
    question: str = Field(description="The question prompt")
    options: list[str] = Field(min_length=2, description="Multiple-choice options (e.g., A, B, C, D)")
    correct_option: str = Field(description="The correct answer option")
    explanation: str = Field(description="Why the correct option is right")


class QuizResponse(BaseModel):
    """Structured output returned by the Quiz Agent."""

    topic: str = Field(description="Topic covered by the quiz or evaluation")
    difficulty: Literal["easy", "medium", "hard"] = Field(description="Quiz difficulty level")
    questions: list[QuizQuestion] = Field(default_factory=list, description="Generated quiz questions")
    evaluation_feedback: Optional[str] = Field(
        default=None, description="Feedback when grading student-submitted answers"
    )
    score_percentage: Optional[float] = Field(
        default=None, ge=0.0, le=100.0, description="Percentage score if answers were graded"
    )


class SafetyCheckResult(BaseModel):
    """Structured output returned by the Academic Safety Agent for guardrails."""

    is_safe: bool = Field(description="True if the request/output follows academic integrity & safety rules")
    violation_category: str = Field(
        description="Category such as 'none', 'cheating_request', 'harmful_content', or 'pii_leak'"
    )
    reasoning: str = Field(description="Brief explanation of the safety decision")
    safe_alternative: str = Field(
        description="Helpful educational alternative if unsafe, or empty string if safe"
    )


class HandoffReason(BaseModel):
    """Structured metadata passed during agent handoffs via `on_handoff`."""

    reason: str = Field(description="Why the Coordinator is handing off to this specialist")
    student_goal: str = Field(description="Concise summary of the student's goal")
