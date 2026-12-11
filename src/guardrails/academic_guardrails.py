"""Input and Output Guardrail implementations using @input_guardrail and @output_guardrail.

Demonstrates OpenAI Agents SDK Concept 5: Guardrails.
"""

from __future__ import annotations

import re
from typing import Any

from pydantic import BaseModel
from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    Runner,
    TResponseInputItem,
    input_guardrail,
    output_guardrail,
)

from src.agents_system.safety_agent import (
    academic_input_safety_agent,
    academic_output_safety_agent,
)
from src.context.student_context import StudentContext
from src.models.schemas import SafetyCheckResult

_SECRET_PATTERN = re.compile(r"(sk-[A-Za-z0-9_-]{12,}|\b\d{3}-\d{2}-\d{4}\b)")


def _serialize_output(agent_output: Any) -> str:
    """Convert string or Pydantic BaseModel agent output into inspectable text."""
    if isinstance(agent_output, BaseModel):
        return agent_output.model_dump_json(indent=2)
    return str(agent_output)


@input_guardrail
async def academic_input_guardrail(
    ctx: RunContextWrapper[StudentContext],
    agent: Agent[StudentContext],
    user_input: str | list[TResponseInputItem],
) -> GuardrailFunctionOutput:
    """Validate incoming student requests before or alongside Coordinator execution."""
    safety_run = await Runner.run(
        academic_input_safety_agent,
        user_input,
        context=ctx.context,
    )
    safety_result = safety_run.final_output_as(SafetyCheckResult)
    return GuardrailFunctionOutput(
        output_info=safety_result,
        tripwire_triggered=not safety_result.is_safe,
    )


@output_guardrail
async def academic_output_guardrail(
    ctx: RunContextWrapper[StudentContext],
    agent: Agent[StudentContext],
    agent_output: Any,
) -> GuardrailFunctionOutput:
    """Validate agent outputs for academic integrity, safety, and accidental PII/secret leaks."""
    serialized = _serialize_output(agent_output)

    # Fast deterministic check for leaked API keys or SSN-like strings before calling LLM.
    if _SECRET_PATTERN.search(serialized):
        blocked = SafetyCheckResult(
            is_safe=False,
            violation_category="pii_leak",
            reasoning="Detected a potential API key or sensitive personal identifier in output.",
            safe_alternative="Output redacted to protect private credentials or personal data.",
        )
        return GuardrailFunctionOutput(
            output_info=blocked,
            tripwire_triggered=True,
        )

    safety_run = await Runner.run(
        academic_output_safety_agent,
        f"Inspect this agent response from {agent.name}:\n{serialized}",
        context=ctx.context,
    )
    safety_result = safety_run.final_output_as(SafetyCheckResult)
    return GuardrailFunctionOutput(
        output_info=safety_result,
        tripwire_triggered=not safety_result.is_safe,
    )
