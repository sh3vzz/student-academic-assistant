"""Custom TracingProcessor for inspecting agent execution, tool calls, and handoffs.

Demonstrates OpenAI Agents SDK Concept 11: Tracing.
Registered with `add_trace_processor(...)` so OpenAI's built-in remote dashboard
tracing stays active while we also capture local human-readable and JSON traces.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.tracing import TracingProcessor, add_trace_processor


class LocalAcademicTracingProcessor(TracingProcessor):
    """Records traces and spans to console and a local JSON file (`logs/traces.json`)."""

    def __init__(self, log_path: str = "logs/traces.json", console_enabled: bool = True) -> None:
        self.log_path = Path(log_path)
        self.console_enabled = console_enabled
        self._lock = threading.Lock()
        self.completed_traces: list[dict[str, Any]] = []
        self._active_traces: dict[str, dict[str, Any]] = {}
        self._spans_by_trace: dict[str, list[dict[str, Any]]] = {}

    @staticmethod
    def _utc_now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _extract_span_summary(span: Any) -> dict[str, Any]:
        span_data = getattr(span, "span_data", None)
        span_type = getattr(span_data, "type", type(span_data).__name__ if span_data else "unknown")
        details: dict[str, Any] = {
            "span_id": getattr(span, "span_id", ""),
            "parent_id": getattr(span, "parent_id", None),
            "type": span_type,
            "started_at": getattr(span, "started_at", None),
            "ended_at": getattr(span, "ended_at", None),
        }

        for attr in ("name", "from_agent", "to_agent", "input", "output", "triggered", "model"):
            val = getattr(span_data, attr, None)
            if val is not None:
                details[attr] = str(val)[:200]

        extra_data = getattr(span_data, "data", None)
        if isinstance(extra_data, dict) and extra_data:
            details["data"] = {k: str(v)[:200] for k, v in extra_data.items()}

        err = getattr(span, "error", None)
        if err:
            details["error"] = str(err)
        return details

    def on_trace_start(self, trace: Any) -> None:
        trace_id = getattr(trace, "trace_id", "unknown")
        workflow_name = getattr(trace, "name", "AgentWorkflow")
        group_id = getattr(trace, "group_id", None)
        with self._lock:
            self._active_traces[trace_id] = {
                "trace_id": trace_id,
                "workflow_name": workflow_name,
                "group_id": group_id,
                "started_at": self._utc_now(),
                "spans": [],
            }
            self._spans_by_trace[trace_id] = []

        if self.console_enabled:
            print(f"[TRACE START] workflow='{workflow_name}' trace_id={trace_id}")

    def on_trace_end(self, trace: Any) -> None:
        trace_id = getattr(trace, "trace_id", "unknown")
        with self._lock:
            record = self._active_traces.pop(
                trace_id,
                {
                    "trace_id": trace_id,
                    "workflow_name": getattr(trace, "name", "AgentWorkflow"),
                    "group_id": getattr(trace, "group_id", None),
                    "started_at": self._utc_now(),
                    "spans": [],
                },
            )
            record["ended_at"] = self._utc_now()
            record["spans"] = self._spans_by_trace.pop(trace_id, [])
            self.completed_traces.append(record)

        if self.console_enabled:
            print(
                f"[TRACE END]   trace_id={trace_id} | spans_recorded={len(record['spans'])}"
            )
        self.force_flush()

    def on_span_start(self, span: Any) -> None:
        # Spans are captured cleanly once completed in `on_span_end` with timing & output.
        return

    def on_span_end(self, span: Any) -> None:
        trace_id = getattr(span, "trace_id", "unknown")
        summary = self._extract_span_summary(span)
        with self._lock:
            self._spans_by_trace.setdefault(trace_id, []).append(summary)

        if self.console_enabled:
            label = summary.get("name") or summary.get("to_agent") or summary.get("type")
            print(f"  [SPAN] type={summary['type']} label={label}")

    def force_flush(self) -> None:
        """Persist recorded traces to `logs/traces.json`."""
        with self._lock:
            if not self.completed_traces:
                return
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            payload = list(self.completed_traces)
            self.log_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def shutdown(self) -> None:
        """Flush buffered traces and clear active tracking maps."""
        self.force_flush()
        with self._lock:
            self._active_traces.clear()
            self._spans_by_trace.clear()


_REGISTERED_PROCESSOR: LocalAcademicTracingProcessor | None = None


def setup_tracing(
    log_path: str = "logs/traces.json", console_enabled: bool = True
) -> LocalAcademicTracingProcessor:
    """Register the local tracing processor once while keeping OpenAI's default tracer."""
    global _REGISTERED_PROCESSOR
    if _REGISTERED_PROCESSOR is None:
        processor = LocalAcademicTracingProcessor(
            log_path=log_path, console_enabled=console_enabled
        )
        add_trace_processor(processor)
        _REGISTERED_PROCESSOR = processor
    return _REGISTERED_PROCESSOR
