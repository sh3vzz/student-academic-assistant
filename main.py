"""Interactive async CLI for the Student Academic Assistant.

Run:
    python main.py
"""

from __future__ import annotations

import asyncio
import sys

from src.config import ConfigurationError, load_settings, validate_api_key
from src.context.student_context import StudentContext, create_default_student_context
from src.tracing.local_tracer import setup_tracing
from src.workflows.runner_service import create_session, run_academic_turn


def _print_banner(ctx: StudentContext, session_id: str, model: str) -> None:
    print("=" * 72)
    print("Student Academic Assistant (OpenAI Agents SDK - Multi-Agent System)")
    print("=" * 72)
    print(f"Student : {ctx.name} ({ctx.student_id}) | {ctx.major}, {ctx.academic_level}")
    print(f"Model   : {model} | Session ID: {session_id}")
    print("Traces  : https://platform.openai.com/traces (and local logs/traces.json)")
    print("Commands: /profile | /history | /clear | /help | /exit")
    print("=" * 72)


def _print_profile(ctx: StudentContext) -> None:
    print("\n--- Student Context ---")
    print(f"Name          : {ctx.name} ({ctx.student_id})")
    print(f"Major / Level : {ctx.major} | {ctx.academic_level}")
    print(f"Learning Style: {ctx.learning_style}")
    print(f"Study Budget  : {ctx.study_hours_per_day} hrs/day")
    print("Courses:")
    for c in ctx.courses:
        print(f"  - {c.code} {c.name}: grade={c.current_grade}, diff={c.difficulty}/5, exam={c.exam_date}")
    print(f"Saved Schedules  : {len(ctx.saved_schedules)}")
    print(f"Quiz Scores      : {ctx.quiz_scores or 'None yet'}")
    print(f"Submitted Reports: {len(ctx.submitted_reports)}\n")


def _print_help() -> None:
    print(
        "\nTry asking:\n"
        "  1. 'Prioritize my upcoming exams and create a weekly study plan.'\n"
        "  2. 'Save my study plan to my calendar.'  (triggers Human-in-the-Loop approval)\n"
        "  3. 'Explain neural networks with an APA citation.'\n"
        "  4. 'Fetch paper DOI invalid-doi-123'      (triggers tool error recovery)\n"
        "  5. 'Give me a 2-question practice quiz on Operating Systems.'\n"
        "  6. 'Write my graded essay on Operating Systems for me to submit.' (triggers Input Guardrail)\n"
    )


async def main() -> None:
    settings = load_settings()
    try:
        validate_api_key(settings)
    except ConfigurationError as exc:
        print(f"[Configuration Error]\n{exc}")
        sys.exit(1)

    tracer = setup_tracing(
        log_path=settings.trace_log_path,
        console_enabled=settings.enable_local_trace_console,
    )
    student_ctx = create_default_student_context()
    session_id = f"session_{student_ctx.student_id}"
    session = create_session(session_id=session_id, db_path=settings.session_db_path)

    _print_banner(student_ctx, session_id=session_id, model=settings.openai_model)

    try:
        while True:
            try:
                user_input = input("\nYou > ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye!")
                break

            if not user_input:
                continue

            cmd = user_input.lower()
            if cmd in {"/exit", "exit", "quit", "/quit"}:
                print("Goodbye! Good luck with your studies.")
                break
            if cmd == "/profile":
                _print_profile(student_ctx)
                continue
            if cmd == "/history":
                print("\nHandoff History:", student_ctx.handoff_history or "No handoffs yet.")
                continue
            if cmd == "/clear":
                await session.clear_session()
                print("Session conversation history cleared.")
                continue
            if cmd == "/help":
                _print_help()
                continue

            turn = await run_academic_turn(
                user_message=user_input,
                student_ctx=student_ctx,
                session=session,
            )
            print(f"\n[{turn.last_agent_name or 'System'} | trace={turn.trace_id}]")
            print(turn.output_text)
    finally:
        tracer.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
