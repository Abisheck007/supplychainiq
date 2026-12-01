"""Shared execution instrumentation; no business payloads in telemetry."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from functools import wraps
from typing import Literal

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

from app.observability.metrics import record_agent_execution

logger = logging.getLogger(__name__)
tracer = trace.get_tracer("supplychainiq")


@contextmanager
def execution_span(name: str, attributes: dict):
    # Suppress automatic exception messages/stack traces at this boundary.
    # Existing lower-level instrumentation has its own redaction policy.
    with tracer.start_as_current_span(
        name,
        attributes=attributes,
        record_exception=False,
        set_status_on_exception=False,
    ) as current:
        try:
            yield current
        except BaseException:
            current.set_status(Status(StatusCode.ERROR))
            raise


async def run_instrumented_agent(
    agent,
    *,
    task: str,
    context,
    source: Literal["copilot", "workflow", "agent_api", "orchestrator"],
):
    """Count one attempted agent invocation, including returned failures.

    Call this once at each dispatch boundary; do not instrument agent.run twice.
    The supplied context and result remain unchanged for API compatibility.
    """
    with execution_span(
        "supplychain.agent.execution",
        {
            "agent.name": agent.name,
            "agent.source": source,
        },
    ) as current:
        # Metric failures must not prevent authorized business execution.
        try:
            record_agent_execution(agent_name=agent.name)
        except Exception:
            logger.warning("Agent metric recording failed")
        result = await agent.run(task=task, context=context)
        current.set_attribute("agent.success", result.success)
        if not result.success:
            current.set_status(Status(StatusCode.ERROR))
        return result


def workflow_phase(phase: Literal["start", "resume"]):
    """One span per active request, not a span held open for human approval."""

    def decorate(fn):
        @wraps(fn)
        async def wrapped(*args, **kwargs):
            with execution_span(
                "supplychain.workflow." + phase,
                {
                    "workflow.name": "purchase_replenishment",
                    "workflow.phase": phase,
                },
            ) as current:
                result = await fn(*args, **kwargs)
                current.set_attribute("workflow.status", result["status"])
                current.set_attribute("workflow.id", result["workflow_id"])
                current.set_attribute(
                    "workflow.replay", bool(result.get("idempotent_replay"))
                )
                return result

        return wrapped

    return decorate
