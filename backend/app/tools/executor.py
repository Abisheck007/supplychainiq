from __future__ import annotations

from typing import Any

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
        *,
        idempotency_key: str | None = None,
    ) -> ToolExecutionResult:
        from app.tools.registry.tool_executor import (
            ToolExecutor as CanonicalExecutor,
            ToolPermissionDeniedError,
            ToolApprovalRequiredError,
            ToolExecutionError,
        )

        results = []
        try:
            result = await CanonicalExecutor().execute(
                tool_name=tool_name,
                arguments=arguments,
                user=user,
                idempotency_key=idempotency_key,
                guardrail_events=results,
            )
            return ToolExecutionResult(
                True, "executed", tool_name, data=result["result"], results=results
            )
        except ToolPermissionDeniedError as exc:
            return ToolExecutionResult(
                False, "blocked", tool_name, results=results, error=str(exc)
            )
        except ToolApprovalRequiredError as exc:
            return ToolExecutionResult(
                False, "approval_required", tool_name, results=results, error=str(exc)
            )
        except ToolExecutionError as exc:
            return ToolExecutionResult(
                False, "execution_failed", tool_name, results=results, error=str(exc)
            )


# ==========================================================
# GLOBAL TOOL EXECUTOR
# ==========================================================


tool_executor = ToolExecutor()
