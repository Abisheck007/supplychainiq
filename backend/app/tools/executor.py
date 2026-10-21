from __future__ import annotations

from time import perf_counter
from typing import Any
import inspect

from app.guardrails.tool.tool_guardrail import (
    run_tool_guardrail,
)

from app.tools.registry.tool_registry import (
    tool_registry,
)

from app.observability.tracing import (
    span,
    get_current_trace_id,
)

from app.observability.metrics import (
    record_tool_execution,
)

# ==========================================================
# TOOL EXECUTION RESULT
# ==========================================================


class ToolExecutionResult:
    """
    Standardized result returned by ToolExecutor.
    """

    def __init__(
        self,
        success: bool,
        decision: str,
        tool_name: str,
        data: Any = None,
        results: list | None = None,
        error: str | None = None,
    ):

        self.success = success
        self.decision = decision
        self.tool_name = tool_name
        self.data = data
        self.results = results or []
        self.error = error

    def to_dict(self):

        return {
            "success": self.success,
            "decision": self.decision,
            "tool_name": self.tool_name,
            "data": self.data,
            "results": self.results,
            "error": self.error,
        }


# ==========================================================
# TOOL EXECUTOR
# ==========================================================


class ToolExecutor:
    """
    Executes registered SupplyChainIQ tools.

    IMPORTANT:

    No tool is executed before the guardrail
    approves the request.

    Flow:

        Tool Request
             ↓
        Tool Registry
             ↓
        OpenTelemetry Tool Span
             ↓
        Tool Guardrail
             ↓
        ┌───────────────┬───────────────────┐
        ↓               ↓                   ↓
      BLOCK       APPROVAL_REQUIRED       ALLOW
        ↓               ↓                   ↓
      Return          Return          Tool Handler
                                            ↓
                                        Result
    """

    async def execute(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        user: dict[str, Any],
    ) -> ToolExecutionResult:

        start_time = perf_counter()

        arguments = arguments or {}

        # ==================================================
        # 1. CHECK REGISTRY
        # ==================================================

        if not tool_registry.exists(tool_name):

            return ToolExecutionResult(
                success=False,
                decision="blocked",
                tool_name=tool_name,
                error=(f"Tool '{tool_name}' is not registered."),
            )

        tool = tool_registry.get(tool_name)

        # ==================================================
        # 2. OPEN OPENTELEMETRY TOOL SPAN
        # ==================================================

        with span(
            "supplychain.tool.execution",
            {
                "tool.name": tool_name,
            },
        ) as tool_span:

            # --------------------------------------------------
            # Attach current OTel trace ID
            # --------------------------------------------------

            trace_id = get_current_trace_id()

            if trace_id:

                tool_span.set_attribute(
                    "supplychain.trace_id",
                    trace_id,
                )

            # ==================================================
            # 3. RUN TOOL GUARDRAIL
            # ==================================================

            decision, guardrail_results = await run_tool_guardrail(
                tool_name=tool_name,
                arguments=arguments,
                user=user,
            )

            # --------------------------------------------------
            # Guardrail result metadata
            # --------------------------------------------------

            tool_span.set_attribute(
                "tool.guardrail.decision",
                str(decision),
            )

            # ==================================================
            # 4. BLOCKED BY GUARDRAIL
            # ==================================================

            if decision is False:

                tool_span.set_attribute(
                    "tool.status",
                    "blocked",
                )

                return ToolExecutionResult(
                    success=False,
                    decision="blocked",
                    tool_name=tool_name,
                    results=[result.model_dump() for result in guardrail_results],
                )

            # ==================================================
            # 5. HUMAN APPROVAL REQUIRED
            # ==================================================

            if decision == "approval_required":

                tool_span.set_attribute(
                    "tool.status",
                    "approval_required",
                )

                return ToolExecutionResult(
                    success=False,
                    decision="approval_required",
                    tool_name=tool_name,
                    results=[result.model_dump() for result in guardrail_results],
                )

            # ==================================================
            # 6. ENSURE HANDLER EXISTS
            # ==================================================

            if tool.function is None:

                tool_span.set_attribute(
                    "tool.status",
                    "handler_missing",
                )

                return ToolExecutionResult(
                    success=False,
                    decision="blocked",
                    tool_name=tool_name,
                    error=(f"Tool '{tool_name}' has no handler."),
                )

            # ==================================================
            # 7. EXECUTE ACTUAL TOOL
            # ==================================================

            try:

                result = tool.function(**arguments)

                # Support both async and sync handlers
                if inspect.isawaitable(result):
                    result = await result

                # --------------------------------------------------
                # Calculate duration
                # --------------------------------------------------

                duration_ms = (perf_counter() - start_time) * 1000

                # --------------------------------------------------
                # OpenTelemetry attributes
                # --------------------------------------------------

                tool_span.set_attribute(
                    "tool.status",
                    "success",
                )

                tool_span.set_attribute(
                    "tool.duration_ms",
                    duration_ms,
                )

                # --------------------------------------------------
                # Record metric
                # --------------------------------------------------

                record_tool_execution(
                    tool_name=tool_name,
                    status="success",
                    duration_ms=duration_ms,
                )

                # ==================================================
                # 8. RETURN SUCCESS
                # ==================================================

                return ToolExecutionResult(
                    success=True,
                    decision="executed",
                    tool_name=tool_name,
                    data=result,
                    results=[result.model_dump() for result in guardrail_results],
                )

            # ==================================================
            # 9. TOOL EXECUTION FAILURE
            # ==================================================

            except Exception as exc:

                duration_ms = (perf_counter() - start_time) * 1000

                tool_span.set_attribute(
                    "tool.status",
                    "execution_failed",
                )

                tool_span.set_attribute(
                    "tool.duration_ms",
                    duration_ms,
                )

                record_tool_execution(
                    tool_name=tool_name,
                    status="execution_failed",
                    duration_ms=duration_ms,
                )

                return ToolExecutionResult(
                    success=False,
                    decision="execution_failed",
                    tool_name=tool_name,
                    error=str(exc),
                    results=[result.model_dump() for result in guardrail_results],
                )


# ==========================================================
# GLOBAL TOOL EXECUTOR
# ==========================================================


tool_executor = ToolExecutor()
