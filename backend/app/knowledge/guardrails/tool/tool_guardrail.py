from typing import Any

from app.guardrails.tool.tool_permission_check import ToolPermissionChecker
from app.guardrails.tool.argument_validator import ToolArgumentValidator
from app.guardrails.tool.action_validator import ToolActionValidator
from app.schemas.guardrails import (
    GuardrailAction,
    GuardrailResult,
    GuardrailType,
)
from app.tools.registry.tool_schema import ToolDefinition
from app.observability.metrics import (
    record_guardrail_execution,
    record_guardrail_block,
    record_guardrail_escalation,
)


def _matches_verified_approval(
    *,
    approval: dict[str, Any] | None,
    arguments: dict[str, Any],
    user: dict[str, Any],
) -> bool:
    """
    Validate a server-fetched approval against the exact PO proposal.

    The approval must come from a tenant-scoped database lookup.
    Never accept an approval object directly from an API caller.
    """

    if not approval:
        return False

    if approval.get("status") != "approved":
        return False

    if approval.get("tenant_id") != user.get("tenant_id"):
        return False

    approval_payload = approval.get("payload") or {}

    # Workflow approvals store the proposal under "purchase_order".
    # Also support flat payloads for compatibility with other callers.
    approved_proposal = (
        approval_payload.get("purchase_order")
        if isinstance(approval_payload.get("purchase_order"), dict)
        else approval_payload
    )

    required_fields = (
        "supplier_id",
        "product_id",
        "quantity",
        "amount",
    )

    for field in required_fields:
        if field not in approved_proposal or field not in arguments:
            return False

    try:
        approved_quantity = int(approved_proposal["quantity"])
        requested_quantity = int(arguments["quantity"])

        approved_amount = float(approved_proposal["amount"])
        requested_amount = float(arguments["amount"])

    except (TypeError, ValueError, OverflowError):
        return False

    import math

    if not math.isfinite(approved_amount) or not math.isfinite(requested_amount):
        return False

    return (
        str(approved_proposal["supplier_id"]) == str(arguments["supplier_id"])
        and str(approved_proposal["product_id"]) == str(arguments["product_id"])
        and approved_quantity == requested_quantity
        and approved_amount == requested_amount
    )


async def run_tool_guardrail(
    tool: ToolDefinition,
    arguments: dict[str, Any],
    user: dict[str, Any],
    verified_approval: dict[str, Any] | None = None,
) -> tuple[bool | str, list[GuardrailResult]]:
    """
    Execute the complete tool guardrail pipeline.

    Returns:
        True:
            Tool execution is allowed.

        False:
            Tool execution is blocked.

        "approval_required":
            Tool execution requires human approval.
    """

    results: list[GuardrailResult] = []

    arguments = arguments or {}
    user = user or {}

    record_guardrail_execution(
        guardrail_type="tool",
    )

    # =========================================================
    # 1. PERMISSION CHECK
    # =========================================================

    permission = ToolPermissionChecker.check(
        tool=tool,
        user=user,
    )

    results.append(
        GuardrailResult(
            allowed=permission["allowed"],
            action=(
                GuardrailAction.ALLOW
                if permission["allowed"]
                else GuardrailAction.BLOCK
            ),
            guardrail_type=GuardrailType.TOOL,
            check="tool_permission",
            reason=permission.get("reason"),
            metadata={
                "tool_name": tool.name,
                "role": user.get("role"),
            },
        )
    )

    if not permission["allowed"]:
        record_guardrail_block(
            guardrail_type="tool",
            check="tool_permission",
        )
        return False, results

    # =========================================================
    # 2. ARGUMENT VALIDATION
    # =========================================================

    argument_result = ToolArgumentValidator.validate(
        tool_name=tool.name,
        arguments=arguments,
    )

    results.append(
        GuardrailResult(
            allowed=argument_result["valid"],
            action=(
                GuardrailAction.ALLOW
                if argument_result["valid"]
                else GuardrailAction.BLOCK
            ),
            guardrail_type=GuardrailType.TOOL,
            check="argument_validation",
            reason=argument_result.get("reason"),
            metadata={
                "tool_name": tool.name,
            },
        )
    )

    if not argument_result["valid"]:
        record_guardrail_block(
            guardrail_type="tool",
            check="argument_validation",
        )
        return False, results

    # =========================================================
    # 3. BUSINESS / ACTION VALIDATION
    # =========================================================

    business_result = ToolActionValidator.validate(
        tool_name=tool.name,
        arguments=arguments,
    )

    business_action = business_result.action

    # An escalation can only be cleared by a verified,
    # tenant-scoped approval matching this exact proposal.
    approval_matches = business_action == "escalate" and _matches_verified_approval(
        approval=verified_approval,
        arguments=arguments,
        user=user,
    )

    if business_action == "block":
        guardrail_action = GuardrailAction.BLOCK
        allowed = False

    elif business_action == "escalate" and not approval_matches:
        guardrail_action = GuardrailAction.ESCALATE
        allowed = False

    else:
        guardrail_action = GuardrailAction.ALLOW
        allowed = True

    results.append(
        GuardrailResult(
            allowed=allowed,
            action=guardrail_action,
            guardrail_type=GuardrailType.TOOL,
            check="business_rule",
            reason=(
                "Verified approval matches the requested proposal."
                if approval_matches
                else business_result.reason
            ),
            metadata={
                "tool_name": tool.name,
                **business_result.metadata,
                "verified_approval": approval_matches,
            },
        )
    )

    # =========================================================
    # 4. FINAL DECISION
    # =========================================================

    if business_action == "block":
        record_guardrail_block(
            guardrail_type="tool",
            check="business_rule",
        )
        return False, results

    if business_action == "escalate" and not approval_matches:
        record_guardrail_escalation(
            guardrail_type="tool",
            check="business_rule",
        )
        return "approval_required", results

    return True, results
