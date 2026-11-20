from typing import Any, Dict

from app.agents.base.agent_context import AgentContext

from app.orchestration.planner import (
    planner,
    PlanningError,
)

from app.orchestration.agent_router import (
    agent_router,
    AgentRoutingError,
)

from app.orchestration.context_manager import (
    OrchestrationContext,
)

from app.orchestration.state_manager import (
    OrchestrationState,
)

from app.observability.tracing import (
    span,
    get_current_trace_id,
)

from app.observability.metrics import (
    start_timer,
    elapsed_ms,
    record_workflow_success,
    record_workflow_failure,
    record_agent_execution,
)


class OrchestrationError(Exception):
    """
    Raised when orchestration fails.
    """

    pass


class Orchestrator:
    """
    Central orchestration engine for SupplyChainIQ.

    OpenTelemetry is the source of truth for tracing.

    Flow:

        User Request
            ↓
        OpenTelemetry Trace
            ↓
        Orchestration
            ↓
        Planner
            ↓
        Agent Router
            ↓
        AgentContext
            ↓
        Registered Agent
            ↓
        Tool Executor
            ↓
        Tool Guardrail
            ↓
        Tool
            ↓
        Business Service
            ↓
        MongoDB
            ↓
        Agent Result
    """

    async def execute(
        self,
        task: str,
        user: Dict[str, Any] | None = None,
        metadata: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:

        workflow_name = "supplychain.orchestration"
        start_time = start_timer()

        # ==================================================
        # 1. CREATE ORCHESTRATION CONTEXT
        # ==================================================

        context = OrchestrationContext(
            task=task,
            user=user,
            metadata=metadata,
        )

        # ==================================================
        # 2. OPEN ORCHESTRATION SPAN
        # ==================================================

        try:

            with span(
                workflow_name,
                {
                    "workflow.name": workflow_name,
                    "workflow.task": task,
                },
            ) as orchestration_span:

                # --------------------------------------------------
                # OpenTelemetry is the source of truth.
                # --------------------------------------------------

                otel_trace_id = get_current_trace_id()

                if otel_trace_id:
                    orchestration_span.set_attribute(
                        "supplychain.trace_id",
                        otel_trace_id,
                    )

                # --------------------------------------------------
                # Keep the application context correlated with
                # the OpenTelemetry trace.
                #
                # IMPORTANT:
                # This does NOT generate a new trace ID.
                # It copies the active OTel trace ID into the
                # application context for correlation.
                # --------------------------------------------------

                if otel_trace_id:
                    context.trace_id = otel_trace_id

                # ==================================================
                # 3. PLANNING
                # ==================================================

                context.metadata["state"] = OrchestrationState.PLANNING.value

                with span(
                    "supplychain.planning",
                    {
                        "workflow.name": workflow_name,
                        "planning.task": task,
                    },
                ):

                    plan = planner.plan(
                        task=task,
                        metadata=metadata,
                    )

                context.set_plan(plan)

                context.metadata["state"] = OrchestrationState.PLANNED.value

                # --------------------------------------------------
                # Add useful planning attributes to the parent span.
                # --------------------------------------------------

                orchestration_span.set_attribute(
                    "agent.name",
                    plan.get("agent_name", "unknown"),
                )

                # ==================================================
                # 4. AGENT ROUTING
                # ==================================================

                context.metadata["state"] = OrchestrationState.ROUTING.value

                with span(
                    "supplychain.agent.routing",
                    {
                        "workflow.name": workflow_name,
                        "agent.name": plan.get(
                            "agent_name",
                            "unknown",
                        ),
                    },
                ):

                    agent = agent_router.route(plan["agent_name"])

                # ==================================================
                # 5. CREATE AGENT CONTEXT
                # ==================================================
                #
                # The planner produces structured arguments.
                #
                # Example:
                #
                #     {
                #         "product_id": "P1001"
                #     }
                #
                # These arguments are carried into AgentContext.
                #
                # The selected agent can then access them through:
                #
                #     context.arguments
                #
                # This prevents the agent from unnecessarily
                # re-parsing the natural-language task.
                # ==================================================

                agent_context = AgentContext(
                    user=user or {},
                    trace_id=get_current_trace_id(),
                    arguments=plan.get("arguments") or {},
                    metadata=metadata or {},
                )

                # ==================================================
                # 6. AGENT EXECUTION
                # ==================================================

                context.metadata["state"] = OrchestrationState.EXECUTING.value

                agent_name = plan["agent_name"]

                with span(
                    "supplychain.agent.execution",
                    {
                        "workflow.name": workflow_name,
                        "agent.name": agent_name,
                        "agent.task": plan["task"],
                    },
                ):

                    result = await agent.run(
                        task=plan["task"],
                        context=agent_context,
                    )

                    record_agent_execution(
                        agent_name=agent_name,
                    )

                context.set_result(result)

                # ==================================================
                # 7. COMPLETED
                # ==================================================

                context.metadata["state"] = OrchestrationState.COMPLETED.value

                # ==================================================
                # 8. AGENT RESULT → DICTIONARY
                # ==================================================

                if hasattr(result, "to_dict"):
                    result_data = result.to_dict()
                else:
                    result_data = result

                # ==================================================
                # 9. WORKFLOW METRICS
                # ==================================================

                duration_ms = elapsed_ms(start_time)

                record_workflow_success(
                    workflow_name=workflow_name,
                    duration_ms=duration_ms,
                )

                # ==================================================
                # 10. FINAL TRACE ID
                # ==================================================

                final_trace_id = get_current_trace_id()

                return {
                    "success": True,
                    "trace_id": final_trace_id,
                    "task": task,
                    "plan": plan,
                    "agent_name": plan["agent_name"],
                    "result": result_data,
                    "metadata": context.metadata,
                }

        # ==================================================
        # PLANNER / ROUTER ERRORS
        # ==================================================

        except (
            PlanningError,
            AgentRoutingError,
        ) as exc:

            context.metadata["state"] = OrchestrationState.FAILED.value

            duration_ms = elapsed_ms(start_time)

            record_workflow_failure(
                workflow_name=workflow_name,
                duration_ms=duration_ms,
            )

            raise OrchestrationError(str(exc)) from exc

        # ==================================================
        # GENERAL ORCHESTRATION ERRORS
        # ==================================================

        except Exception as exc:

            context.metadata["state"] = OrchestrationState.FAILED.value

            duration_ms = elapsed_ms(start_time)

            record_workflow_failure(
                workflow_name=workflow_name,
                duration_ms=duration_ms,
            )

            raise OrchestrationError(f"Orchestration failed: {str(exc)}") from exc


# ==========================================================
# GLOBAL ORCHESTRATOR
# ==========================================================

orchestrator = Orchestrator()
