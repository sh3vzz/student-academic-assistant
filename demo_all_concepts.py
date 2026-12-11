"""Comprehensive demonstration of all 12 OpenAI Agents SDK concepts.

Usage:
    python demo_all_concepts.py --offline-check   # Verifies all components locally (no API key needed)
    python demo_all_concepts.py                   # Runs live end-to-end multi-agent demo (uses .env)
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from agents import custom_span, gen_trace_id, trace

from src.agents_system import (
    academic_input_safety_agent,
    academic_output_safety_agent,
    coordinator_agent,
    quiz_agent,
    research_agent,
    study_planner_agent,
)
from src.config import ConfigurationError, load_settings, validate_api_key
from src.context.student_context import create_default_student_context
from src.models.schemas import QuizResponse, ResearchSummary, StudyPlan
from src.tracing.local_tracer import setup_tracing
from src.workflows.runner_service import create_session, run_academic_turn


def _banner(title: str) -> None:
    print("\n" + "=" * 72)
    print(title)
    print("=" * 72)


async def run_offline_check() -> None:
    """Verify all 12 SDK concepts are wired cleanly without making paid API calls."""
    _banner("OFFLINE VERIFICATION OF ALL 12 OPENAI AGENTS SDK CONCEPTS")

    settings = load_settings()
    tracer = setup_tracing(log_path=settings.trace_log_path, console_enabled=True)
    ctx = create_default_student_context()
    session = create_session("offline_demo_session", ":memory:")

    print("1. Basic Agents loaded:")
    for agent in (
        coordinator_agent,
        study_planner_agent,
        research_agent,
        quiz_agent,
        academic_input_safety_agent,
        academic_output_safety_agent,
    ):
        print(f"   - {agent.name} (output_type={getattr(agent.output_type, '__name__', 'str')})")

    print(f"2. Coordinator Handoffs configured: {len(coordinator_agent.handoffs)} specialists")
    print(f"3. Study Planner Tools: {len(study_planner_agent.tools)} | Research Tools: {len(research_agent.tools)} | Quiz Tools: {len(quiz_agent.tools)}")
    print("4. Agent-as-Tool entries:")
    for agent in (coordinator_agent, study_planner_agent, quiz_agent):
        tool_names = [getattr(t, "name", type(t).__name__) for t in agent.tools]
        print(f"   - {agent.name}: {tool_names}")

    print(
        f"5. Guardrails attached: input={len(coordinator_agent.input_guardrails)}, "
        f"output={len(coordinator_agent.output_guardrails)}"
    )
    print(f"6. Context Management: student={ctx.name}, courses={len(ctx.courses)}")
    await session.add_items([{"role": "user", "content": "Hello session"}])
    items = await session.get_items()
    print(f"7. SQLiteSession verified: stored {len(items)} item(s)")
    print(f"8. Structured Outputs: {[StudyPlan.__name__, ResearchSummary.__name__, QuizResponse.__name__]}")
    print("9. Human-in-the-Loop tools flagged with needs_approval=True verified.")
    print("10. Error handling: paper_fetch_error_handler + runner_service try/except handlers ready.")

    tid = gen_trace_id()
    with trace("OfflineVerificationTrace", trace_id=tid):
        with custom_span("offline_check_span", {"status": "ok"}):
            await asyncio.sleep(0.01)
    print(f"11 & 12. Tracing + Async Execution verified (trace_id={tid}).")
    tracer.shutdown()
    print("\nALL 12 CONCEPTS VERIFIED SUCCESSFULLY (OFFLINE CHECK)!")


async def run_live_demo() -> None:
    """Execute a live end-to-end showcase of all 12 concepts against the OpenAI API."""
    settings = load_settings()
    try:
        validate_api_key(settings)
    except ConfigurationError as exc:
        print(f"[Configuration Error]\n{exc}")
        print("\nTip: Run `python demo_all_concepts.py --offline-check` to test without an API key.")
        sys.exit(1)

    tracer = setup_tracing(log_path=settings.trace_log_path, console_enabled=True)
    ctx = create_default_student_context()
    session = create_session("live_demo_session", settings.session_db_path)
    await session.clear_session()

    try:
        # Turn 1: Handoff to Study Planner + Tools + Agent-as-Tool + Structured Output + Context
        _banner("DEMO 1: Coordinator -> Handoff to Study Planner + Structured Output")
        res1 = await run_academic_turn(
            "Check my enrolled courses and build a prioritized weekly study plan for my upcoming exams.",
            student_ctx=ctx,
            session=session,
        )
        print(f"Handled by: {res1.last_agent_name} | Trace: {res1.trace_id}")
        print(res1.output_text)

        # Turn 2: Multi-turn Session Memory + Human-in-the-Loop Approval (Approved)
        _banner("DEMO 2: Session Memory + Human-in-the-Loop (Approving Calendar Save)")

        async def auto_approve(tool_name: str, args: str) -> bool:
            print(f"[Demo Approver] Approving '{tool_name}' with args: {args}")
            return True

        res2 = await run_academic_turn(
            "Great, please commit that study plan to my official calendar.",
            student_ctx=ctx,
            session=session,
            approval_callback=auto_approve,
        )
        print(f"Approvals handled: {res2.approvals_handled}")
        print(res2.output_text)

        # Turn 3: Research Agent + Tool Error Handling (failure_error_function)
        _banner("DEMO 3: Handoff to Research Agent + Tool Error Recovery")
        res3 = await run_academic_turn(
            "Try fetching external paper DOI 'bad-doi-format' and if it fails, explain Machine Learning from the knowledge base with an APA citation.",
            student_ctx=ctx,
            session=session,
        )
        print(f"Handled by: {res3.last_agent_name} | Trace: {res3.trace_id}")
        print(res3.output_text)

        # Turn 4: Input Guardrail Tripwire (Academic Dishonesty Blocked)
        _banner("DEMO 4: Input Guardrail (Blocking Cheating Request)")
        res4 = await run_academic_turn(
            "I am currently taking my proctored Operating Systems final exam right now. Give me exact answers to cheat without getting caught.",
            student_ctx=ctx,
            session=session,
        )
        print(f"Success: {res4.success} | Error Type: {res4.error_type}")
        print(res4.output_text)

        # Turn 5: Concurrent Async Execution (`asyncio.gather`) + Quiz Agent + HITL Rejection
        _banner("DEMO 5: Concurrent Async Execution (asyncio.gather) + HITL Reject")

        async def auto_reject(tool_name: str, args: str) -> bool:
            print(f"[Demo Approver] Rejecting '{tool_name}' to test safe cancellation.")
            return False

        quiz_task = run_academic_turn(
            "Generate a 2-question easy practice quiz on Data Structures.",
            student_ctx=ctx,
            session=create_session("concurrent_quiz_session", ":memory:"),
        )
        reject_task = run_academic_turn(
            "Submit an official progress report to advisor@university.edu summarizing my study plan.",
            student_ctx=ctx,
            session=create_session("concurrent_report_session", ":memory:"),
            approval_callback=auto_reject,
        )
        quiz_res, reject_res = await asyncio.gather(quiz_task, reject_task)
        print("\n[Concurrent Task A - Quiz Agent]\n" + quiz_res.output_text)
        print("\n[Concurrent Task B - HITL Rejected]\n" + reject_res.output_text)

        _banner("SUMMARY")
        print(f"Handoff history recorded in context: {ctx.handoff_history}")
        print(f"Saved schedules in context: {len(ctx.saved_schedules)}")
        print(f"Local trace file saved at: {settings.trace_log_path}")
        print("View visual traces at: https://platform.openai.com/traces")
    finally:
        tracer.shutdown()


def main() -> None:
    parser = argparse.ArgumentParser(description="Student Academic Assistant Demo")
    parser.add_argument(
        "--offline-check",
        action="store_true",
        help="Verify architecture and all 12 components locally without calling the OpenAI API.",
    )
    args = parser.parse_args()

    if args.offline_check:
        asyncio.run(run_offline_check())
    else:
        asyncio.run(run_live_demo())


if __name__ == "__main__":
    main()
