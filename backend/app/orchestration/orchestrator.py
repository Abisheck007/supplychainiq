"""Single-agent planning and routing, using the shared Batch B1 boundary."""

from typing import Any, Dict
import logging

from opentelemetry.trace import Status, StatusCode
from app.agents.base.agent_context import AgentContext
from app.orchestration.planner import planner, PlanningError
from app.orchestration.agent_router import agent_router, AgentRoutingError
from app.orchestration.context_manager import OrchestrationContext
from app.orchestration.state_manager import OrchestrationState
from app.observability.execution import execution_span, run_instrumented_agent
from app.observability.tracing import get_current_trace_id
from app.observability.metrics import (
    start_timer,
    elapsed_ms,
    record_workflow_success,
    record_workflow_failure,
)

logger = logging.getLogger(__name__)


class OrchestrationError(Exception):
    pass


def _record_outcome(name: str, start: float, success: bool) -> None:
    # Retain the existing orchestration workflow series and label contract.
    try:
        record = record_workflow_success if success else record_workflow_failure
        record(workflow_name=name, duration_ms=elapsed_ms(start))
    except Exception:
        logger.warning("Orchestration metric recording failed")


class Orchestrator:
    async def execute(
        self,
        task: str,
        user: Dict[str, Any] | None = None,
        metadata: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        workflow_name = "supplychain.orchestration"
        start_time = start_timer()
        context = OrchestrationContext(task=task, user=user, metadata=metadata)
        try:
            with execution_span(
                workflow_name, {"workflow.name": workflow_name}
            ) as current:
                trace_id = get_current_trace_id()
                if trace_id:
                    context.trace_id = trace_id
                    current.set_attribute("supplychain.trace_id", trace_id)
                context.metadata["state"] = OrchestrationState.PLANNING.value
                with execution_span(
                    "supplychain.planning", {"workflow.name": workflow_name}
                ):
                    plan = planner.plan(task=task, metadata=metadata)
                context.set_plan(plan)
                context.metadata["state"] = OrchestrationState.PLANNED.value
                current.set_attribute("agent.name", plan["agent_name"])
                context.metadata["state"] = OrchestrationState.ROUTING.value
                with execution_span(
                    "supplychain.agent.routing",
                    {
                        "workflow.name": workflow_name,
                        "agent.name": plan["agent_name"],
                    },
                ):
                    agent = agent_router.route(plan["agent_name"])
                agent_context = AgentContext(
                    user=user or {},
                    trace_id=get_current_trace_id(),
                    arguments=plan.get("arguments") or {},
                    metadata=dict(metadata or {}),
                )
                context.metadata["state"] = OrchestrationState.EXECUTING.value
                result = await run_instrumented_agent(
                    agent,
                    task=plan["task"],
                    context=agent_context,
                    source="orchestrator",
                )
                context.set_result(result)
                success = bool(result.success)
                context.metadata["state"] = (
                    OrchestrationState.COMPLETED
                    if success
                    else OrchestrationState.FAILED
                ).value
                current.set_attribute(
                    "workflow.status", "success" if success else "failure"
                )
                if not success:
                    current.set_status(Status(StatusCode.ERROR))
                result_data = result.to_dict() if hasattr(result, "to_dict") else result
                response = {
                    "success": success,
                    "trace_id": get_current_trace_id(),
                    "task": task,
                    "plan": plan,
                    "agent_name": plan["agent_name"],
                    "result": result_data,
                    "metadata": context.metadata,
                }
        except (PlanningError, AgentRoutingError) as exc:
            context.metadata["state"] = OrchestrationState.FAILED.value
            _record_outcome(workflow_name, start_time, False)
            raise OrchestrationError(str(exc)) from exc
        except Exception as exc:
            context.metadata["state"] = OrchestrationState.FAILED.value
            _record_outcome(workflow_name, start_time, False)
            raise OrchestrationError("Orchestration failed") from exc
        _record_outcome(workflow_name, start_time, success)
        return response


orchestrator = Orchestrator()
