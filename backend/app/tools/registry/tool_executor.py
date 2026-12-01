from typing import Any, Dict, Optional
import hashlib
import json
import logging
from time import perf_counter

from app.guardrails.tool.tool_guardrail import run_tool_guardrail

from app.observability.metrics import record_tool_execution
from app.observability.tracing import get_current_trace_id, span

from app.reliability.circuit_breaker import circuit_breaker_registry
from app.reliability.exceptions import (
    CircuitOpenError,
    RetryExhaustedError,
)
from app.reliability.idempotency import (
    IdempotencyConflictError,
    idempotency_store,
)
from app.reliability.retry import retry_async
from app.reliability.timeout import (
    OperationTimeoutError,
    run_with_timeout,
)

from app.tools.registry.tool_registry import tool_registry

logger = logging.getLogger(__name__)


class ToolExecutionError(Exception):
    """Base exception for tool execution failures."""


class ToolPermissionDeniedError(ToolExecutionError):
    """Raised when a tool execution is blocked by permissions."""


class ToolApprovalRequiredError(ToolExecutionError):
    """Raised when a tool requires human approval before execution."""


class ToolExecutor:
    # Reliability defaults
    DEFAULT_MAX_ATTEMPTS = 3
    DEFAULT_BASE_DELAY = 0.5
    DEFAULT_MAX_DELAY = 10.0

    DEFAULT_TIMEOUT_SECONDS = 30.0

    DEFAULT_FAILURE_THRESHOLD = 5
    DEFAULT_RECOVERY_TIMEOUT = 30.0

    # State-changing tools require an idempotency key.
    MUTATING_TOOLS = {
        "create_purchase_order",
        "adjust_inventory",
        "cancel_purchase_order",
        "update_supplier",
        "create_shipment",
        "update_shipment",
        "cancel_shipment",
    }

    @staticmethod
    def _request_hash(
        *,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> str:
        """Generate a deterministic hash for an operation."""
        payload = {
            "tool_name": tool_name,
            "arguments": arguments,
        }

        serialized = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )

        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    async def _execute_actual_tool(
        self,
        *,
        tool,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Any:
        """Run a registered tool with timeout and retry protection."""

        async def execute_with_timeout():
            return await run_with_timeout(
                tool.function,
                **arguments,
                timeout_seconds=self.DEFAULT_TIMEOUT_SECONDS,
                operation=f"tool:{tool_name}",
            )

        return await retry_async(
            execute_with_timeout,
            max_attempts=(
                1
                if (tool_name in self.MUTATING_TOOLS or not tool.read_only)
                else self.DEFAULT_MAX_ATTEMPTS
            ),
            base_delay=self.DEFAULT_BASE_DELAY,
            max_delay=self.DEFAULT_MAX_DELAY,
        )

    async def _execute_with_circuit_breaker(
        self,
        *,
        tool,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Any:
        """Execute the retry/timeout stack behind a circuit breaker."""

        breaker = circuit_breaker_registry.get_or_create(
            name=f"tool:{tool_name}",
            failure_threshold=self.DEFAULT_FAILURE_THRESHOLD,
            recovery_timeout=self.DEFAULT_RECOVERY_TIMEOUT,
            success_threshold=1,
        )

        return await breaker.execute(
            self._execute_actual_tool,
            tool=tool,
            tool_name=tool_name,
            arguments=arguments,
        )

    async def _fail_idempotency_safely(
        self,
        *,
        tenant_id: Optional[str],
        idempotency_key: Optional[str],
        error: str,
    ) -> None:
        """
        Best-effort cleanup of a failed operation.

        Cleanup must never hide the original execution error.
        """
        if not tenant_id or not idempotency_key:
            return

        try:
            await idempotency_store.fail(
                tenant_id=str(tenant_id),
                idempotency_key=idempotency_key,
                error=error,
            )
        except Exception:
            # Preserve the original error if cleanup itself fails.
            pass

    async def execute(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        role: Optional[str] = None,
        user: Optional[Dict[str, Any]] = None,
        idempotency_key: Optional[str] = None,
        verified_approval: Optional[Dict[str, Any]] = None,
        *,
        guardrail_events: Optional[list] = None,
    ) -> Dict[str, Any]:
        arguments = dict(arguments or {})

        # --------------------------------------------------------
        # 1. Resolve authenticated user context
        # --------------------------------------------------------
        if not user or not user.get("user_id") or not user.get("role"):
            raise ToolPermissionDeniedError("Authenticated user context is required.")
        user = dict(user)
        role = user["role"]

        tenant_id = user.get("tenant_id")
        trace_id = get_current_trace_id()

        # --------------------------------------------------------
        # 2. Find registered tool
        # --------------------------------------------------------
        tool = tool_registry.get(tool_name)

        if tool is None:
            raise ToolExecutionError(f"Tool not found: {tool_name}")

        # Never accept a caller-controlled tenant for purchase orders.
        # The trusted tenant will be injected below from authenticated
        # user context, after guardrail validation of client arguments.
        if tool_name in {"create_purchase_order", "get_supplier", "get_inventory"}:
            if "tenant_id" in arguments:
                raise ToolPermissionDeniedError(
                    "Do not supply tenant_id in tool arguments. "
                    "Tenant context is derived from the authenticated user."
                )

        # --------------------------------------------------------
        # 3. Create OpenTelemetry span
        # --------------------------------------------------------
        with span(
            "supplychain.tool.execution",
            {
                "tool.name": tool_name,
                "tool.role": role,
                "supplychain.trace_id": trace_id,
            },
        ) as tool_span:
            execution_started = None
            owns_record = False
            try:
                # ------------------------------------------------
                # 4. Tool guardrail
                # ------------------------------------------------
                guardrail_result, guardrail_results = await run_tool_guardrail(
                    tool=tool,
                    arguments=arguments,
                    user=user,
                    verified_approval=verified_approval,
                    idempotency_key=idempotency_key,
                )

                if guardrail_events is not None:
                    guardrail_events.extend(
                        result.model_dump() for result in guardrail_results
                    )

                if guardrail_result is False:
                    tool_span.set_attribute("tool.status", "blocked")

                    record_tool_execution(
                        tool_name=tool_name,
                        status="blocked",
                    )

                    reasons = [
                        result.reason
                        for result in guardrail_results
                        if getattr(result, "reason", None)
                    ]

                    reason = (
                        reasons[-1]
                        if reasons
                        else f"Tool '{tool_name}' execution blocked."
                    )

                    raise ToolPermissionDeniedError(reason)

                # -----------------------------------------------
                # 5. Human approval check
                # -----------------------------------------------
                if guardrail_result == "approval_required":
                    tool_span.set_attribute("tool.status", "approval_required")

                    record_tool_execution(
                        tool_name=tool_name,
                        status="approval_required",
                    )

                    raise ToolApprovalRequiredError(
                        f"Tool '{tool_name}' requires human approval "
                        "before execution."
                    )

                if guardrail_result is not True:
                    raise ToolPermissionDeniedError("Unknown guardrail decision.")
                tool_span.set_attribute("tool.status", "allowed")

                # ------------------------------------------------
                # 6. Prepare trusted execution arguments
                # ------------------------------------------------
                execution_arguments = dict(arguments)

                if tool_name in {
                    "get_supplier",
                    "create_purchase_order",
                    "get_inventory",
                }:

                    if not tenant_id:
                        raise ToolPermissionDeniedError(
                            "Authenticated tenant context is required "
                            "for this tool execution."
                        )

                    execution_arguments["tenant_id"] = str(tenant_id)

                # ------------------------------------------------
                # 7. Determine whether this tool mutates state
                # ------------------------------------------------
                is_mutating_tool = (
                    tool_name in self.MUTATING_TOOLS
                    or getattr(tool, "read_only", True) is False
                )

                idempotency_record = None

                # ------------------------------------------------
                # 8. Idempotency protection for mutations
                # ------------------------------------------------
                if is_mutating_tool:
                    if not tenant_id:
                        raise ToolExecutionError(
                            "Tenant context is required for "
                            "state-changing tool execution."
                        )

                    if not idempotency_key:
                        raise ToolExecutionError(
                            f"Idempotency-Key is required for "
                            f"mutating tool '{tool_name}'."
                        )
                    if tool_name == "create_purchase_order":
                        execution_arguments["idempotency_key"] = idempotency_key

                    # Hash the caller's validated request, not the
                    # server-injected tenant argument.
                    request_hash = self._request_hash(
                        tool_name=tool_name,
                        arguments=arguments,
                    )

                    idempotency_record = await idempotency_store.create_record(
                        tenant_id=str(tenant_id),
                        idempotency_key=idempotency_key,
                        operation=tool_name,
                        request_hash=request_hash,
                        metadata={"trace_id": trace_id},
                    )

                    owns_record = idempotency_record.get("status") == "processing"
                    # Replay the original response for a completed
                    # operation using the same key and same request.
                    if idempotency_record.get(
                        "status"
                    ) == "completed" and not idempotency_record.get("is_new", False):
                        tool_span.set_attribute("tool.status", "idempotent_replay")

                        record_tool_execution(
                            tool_name=tool_name,
                            status="idempotent_replay",
                        )

                        return {
                            "success": True,
                            "tool_name": tool_name,
                            "result": idempotency_record.get("response"),
                            "idempotent_replay": True,
                        }

                if is_mutating_tool and not owns_record:
                    raise ToolExecutionError("Idempotency claim was not acquired.")

                # ------------------------------------------------
                # 9. Circuit breaker -> retry -> timeout -> tool
                # ------------------------------------------------
                execution_started = perf_counter()
                result = await self._execute_with_circuit_breaker(
                    tool=tool,
                    tool_name=tool_name,
                    arguments=execution_arguments,
                )

                # ------------------------------------------------
                # 10. Mark mutation as completed
                # ------------------------------------------------
                if is_mutating_tool and tenant_id and idempotency_key:
                    completed = await idempotency_store.complete(
                        tenant_id=str(tenant_id),
                        idempotency_key=idempotency_key,
                        response=result,
                    )
                    if not completed:
                        raise ToolExecutionError(
                            "Operation completed but its idempotency record could not be finalized; reconcile before retrying."
                        )
                    owns_record = False

                # ------------------------------------------------
                # 11. Record success
                # ------------------------------------------------
                tool_span.set_attribute("tool.status", "success")

                record_tool_execution(
                    tool_name=tool_name,
                    status="success",
                    duration_ms=(perf_counter() - execution_started) * 1000,
                )

                return {
                    "success": True,
                    "tool_name": tool_name,
                    "result": result,
                    "idempotent_replay": False,
                }

            # ----------------------------------------------------
            # Circuit breaker is open
            # ----------------------------------------------------
            except CircuitOpenError as exc:
                await self._fail_idempotency_safely(
                    tenant_id=tenant_id if owns_record else None,
                    idempotency_key=idempotency_key,
                    error=("Circuit breaker is open; the tool " "was not executed."),
                )

                tool_span.set_attribute("tool.status", "circuit_open")

                record_tool_execution(
                    tool_name=tool_name,
                    status="circuit_open",
                )

                raise ToolExecutionError(
                    f"Tool '{tool_name}' is temporarily unavailable "
                    "because its circuit breaker is open."
                ) from exc

            # ----------------------------------------------------
            # Retries exhausted
            # ----------------------------------------------------
            except RetryExhaustedError as exc:
                await self._fail_idempotency_safely(
                    tenant_id=(
                        tenant_id
                        if owns_record
                        and (
                            tool_name == "create_purchase_order"
                            or execution_started is None
                        )
                        else None
                    ),
                    idempotency_key=idempotency_key,
                    error=type(exc).__name__,
                )

                tool_span.set_attribute("tool.status", "retry_exhausted")

                record_tool_execution(
                    tool_name=tool_name,
                    status="retry_exhausted",
                    duration_ms=(
                        (perf_counter() - execution_started) * 1000
                        if execution_started is not None
                        else None
                    ),
                )

                raise ToolExecutionError(
                    f"Tool '{tool_name}' failed after " f"{exc.attempts} attempts."
                ) from exc

            # ----------------------------------------------------
            # Operation timed out
            # ----------------------------------------------------
            except OperationTimeoutError as exc:
                await self._fail_idempotency_safely(
                    tenant_id=(
                        tenant_id
                        if owns_record
                        and (
                            tool_name == "create_purchase_order"
                            or execution_started is None
                        )
                        else None
                    ),
                    idempotency_key=idempotency_key,
                    error=type(exc).__name__,
                )

                tool_span.set_attribute("tool.status", "timeout")

                record_tool_execution(
                    tool_name=tool_name,
                    status="timeout",
                    duration_ms=(
                        (perf_counter() - execution_started) * 1000
                        if execution_started is not None
                        else None
                    ),
                )

                raise ToolExecutionError(f"Tool '{tool_name}' timed out.") from exc

            # ----------------------------------------------------
            # Idempotency key reused incorrectly or operation busy
            # ----------------------------------------------------
            except IdempotencyConflictError as exc:
                tool_span.set_attribute("tool.status", "idempotency_conflict")

                record_tool_execution(
                    tool_name=tool_name,
                    status="idempotency_conflict",
                )

                # Do not mark the existing record as failed here:
                # it may belong to another in-progress request.
                raise ToolExecutionError(str(exc)) from exc

            # ----------------------------------------------------
            # Expected executor errors
            # ----------------------------------------------------
            except ToolExecutionError:
                raise

            # ----------------------------------------------------
            # Unexpected failure
            # ----------------------------------------------------
            except Exception as exc:
                logger.error(
                    "Tool execution failed: tool=%s error_type=%s trace_id=%s",
                    tool_name,
                    type(exc).__name__,
                    trace_id,
                )
                await self._fail_idempotency_safely(
                    tenant_id=(
                        tenant_id
                        if owns_record
                        and (
                            tool_name == "create_purchase_order"
                            or execution_started is None
                        )
                        else None
                    ),
                    idempotency_key=idempotency_key,
                    error=type(exc).__name__,
                )

                tool_span.set_attribute("tool.status", "failed")

                record_tool_execution(
                    tool_name=tool_name,
                    status="failed",
                    duration_ms=(
                        (perf_counter() - execution_started) * 1000
                        if execution_started is not None
                        else None
                    ),
                )

                raise ToolExecutionError(
                    f"Tool '{tool_name}' execution failed. Check backend logs."
                ) from exc


tool_executor = ToolExecutor()
