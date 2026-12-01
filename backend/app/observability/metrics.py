from __future__ import annotations

from time import perf_counter

from opentelemetry import metrics

meter = metrics.get_meter(
    "supplychainiq",
)


# ==========================================================
# WORKFLOW METRICS
# ==========================================================

workflow_counter = meter.create_counter(
    name="supplychainiq.workflow.executions",
    description="Number of workflow executions.",
    unit="1",
)

workflow_failure_counter = meter.create_counter(
    name="supplychainiq.workflow.failures",
    description="Number of failed workflow executions.",
    unit="1",
)

workflow_duration = meter.create_histogram(
    name="supplychainiq.workflow.duration.v2",
    description="Workflow elapsed duration from creation to completion or failure, including approval wait.",
    unit="ms",
)


# ==========================================================
# AGENT METRICS
# ==========================================================

agent_counter = meter.create_counter(
    name="supplychainiq.agent.executions",
    description="Number of agent executions.",
    unit="1",
)


# ==========================================================
# TOOL METRICS
# ==========================================================

tool_counter = meter.create_counter(
    name="supplychainiq.tool.executions",
    description="Number of tool executions.",
    unit="1",
)

tool_duration = meter.create_histogram(
    name="supplychainiq.tool.duration",
    description="Tool execution duration.",
    unit="ms",
)
# ==========================================================
# LLM METRICS
# ==========================================================

llm_counter = meter.create_counter(
    name="supplychainiq.llm.calls",
    description="Number of LLM calls.",
    unit="1",
)


# ==========================================================
# EVALUATION METRICS
# ==========================================================

evaluation_counter = meter.create_counter(
    name="supplychainiq.evaluation.executions",
    description="Number of evaluation executions.",
    unit="1",
)


# ==========================================================
# GUARDRAIL METRICS
# ==========================================================

guardrail_counter = meter.create_counter(
    name="supplychainiq.guardrail.executions",
    description="Number of guardrail executions.",
    unit="1",
)

guardrail_block_counter = meter.create_counter(
    name="supplychainiq.guardrail.blocks",
    description="Number of guardrail blocks.",
    unit="1",
)

guardrail_escalation_counter = meter.create_counter(
    name="supplychainiq.guardrail.escalations",
    description="Number of guardrail escalations.",
    unit="1",
)

# ==========================================================
# COST METRICS
# ==========================================================

cost_counter = meter.create_counter(
    name="supplychainiq.cost.amount",
    description="Total cost recorded by SupplyChainIQ.",
    unit="USD",
)

cost_event_counter = meter.create_counter(
    name="supplychainiq.cost.events",
    description="Number of cost tracking events.",
    unit="1",
)
# ==========================================================
# WORKFLOW RECORDING
# ==========================================================


def record_workflow_success(
    workflow_name: str,
    duration_ms: float | None,
) -> None:

    workflow_counter.add(
        1,
        {
            "workflow.name": workflow_name,
            "workflow.status": "success",
        },
    )

    if duration_ms is not None:
        workflow_duration.record(
            duration_ms,
            {"workflow.name": workflow_name},
        )


def record_workflow_failure(
    workflow_name: str,
    duration_ms: float | None,
) -> None:

    workflow_counter.add(
        1,
        {
            "workflow.name": workflow_name,
            "workflow.status": "failure",
        },
    )

    workflow_failure_counter.add(
        1,
        {
            "workflow.name": workflow_name,
        },
    )

    if duration_ms is not None:
        workflow_duration.record(
            duration_ms,
            {"workflow.name": workflow_name},
        )


# ==========================================================
# AGENT RECORDING
# ==========================================================


def record_agent_execution(
    agent_name: str,
) -> None:

    agent_counter.add(
        1,
        {
            "agent.name": agent_name,
        },
    )


# ==========================================================
# TOOL RECORDING
# ==========================================================


def record_tool_execution(
    tool_name: str,
    status: str = "success",
    duration_ms: float | None = None,
) -> None:

    tool_counter.add(
        1,
        {
            "tool.name": tool_name,
            "tool.status": status,
        },
    )

    if duration_ms is not None:
        tool_duration.record(
            duration_ms,
            {
                "tool.name": tool_name,
            },
        )


# ==========================================================
# LLM RECORDING
# ==========================================================


def record_llm_call(
    model_name: str,
) -> None:

    llm_counter.add(
        1,
        {
            "llm.model": model_name,
        },
    )


# ==========================================================
# EVALUATION RECORDING
# ==========================================================


def record_evaluation(
    evaluation_type: str,
) -> None:

    evaluation_counter.add(
        1,
        {
            "evaluation.type": evaluation_type,
        },
    )


# ==========================================================
# GUARDRAIL RECORDING
# ==========================================================


def record_guardrail_execution(
    guardrail_type: str,
) -> None:

    guardrail_counter.add(
        1,
        {
            "guardrail.type": guardrail_type,
        },
    )


def record_guardrail_block(
    guardrail_type: str,
    check: str,
) -> None:

    guardrail_block_counter.add(
        1,
        {
            "guardrail.type": guardrail_type,
            "guardrail.check": check,
        },
    )


def record_guardrail_escalation(
    guardrail_type: str,
    check: str,
) -> None:

    guardrail_escalation_counter.add(
        1,
        {
            "guardrail.type": guardrail_type,
            "guardrail.check": check,
        },
    )


# ==========================================================
# TIMING
# ==========================================================


def start_timer() -> float:
    return perf_counter()


def elapsed_ms(
    start_time: float,
) -> float:

    return (perf_counter() - start_time) * 1000


# ==========================================================
# COST RECORDING
# ==========================================================


def record_cost(
    cost_type: str,
    amount: float,
    model_name: str | None = None,
) -> None:

    attributes = {
        "cost.type": cost_type,
    }

    if model_name:
        attributes["cost.model"] = model_name

    cost_counter.add(
        float(amount),
        attributes,
    )

    cost_event_counter.add(
        1,
        attributes,
    )


# Separate quality outcome from the number of evaluation attempts.
evaluation_outcomes = meter.create_counter(
    name="supplychainiq.evaluation.outcomes", unit="1",
    description="Evaluation outcomes: passed, failed quality threshold, or execution error.",
)
evaluation_duration = meter.create_histogram(
    name="supplychainiq.evaluation.duration", unit="ms",
    description="Duration of a supported evaluation attempt.",
)

def record_evaluation_outcome(evaluation_type: str, outcome: str, duration_ms: float) -> None:
    attributes = {"evaluation.type": evaluation_type, "evaluation.outcome": outcome}
    evaluation_outcomes.add(1, attributes)
    evaluation_duration.record(duration_ms, attributes)
