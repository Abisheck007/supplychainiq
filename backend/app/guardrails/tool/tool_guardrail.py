from typing import Any

from app.guardrails.tool.verified_approval import matches_verified_approval
from app.tools.registry.tool_registry import tool_registry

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


async def run_tool_guardrail(
    tool: ToolDefinition | None = None,
    arguments: dict[str, Any] | None = None,
    user: dict[str, Any] | None = None,
    verified_approval: dict[str, Any] | None = None,
    *,
    tool_name: str | None = None,
    idempotency_key: str | None = None,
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

    def block(check: str, reason: str):
        results.append(
            GuardrailResult(
                allowed=False,
                action=GuardrailAction.BLOCK,
                guardrail_type=GuardrailType.TOOL,
                check=check,
                reason=reason,
            )
        )
        record_guardrail_block(guardrail_type="tool", check=check)
        return False, results

    if tool is not None and tool_name is not None and tool.name != tool_name:
        return block("tool_registry", "Conflicting tool identifiers.")
    name = tool.name if tool is not None else tool_name
    tool = tool_registry.get(name) if name else None
    if tool is None:
        return block("tool_registry", "Unknown or unregistered tool.")
    if (
        not user.get("user_id")
        or not isinstance(user.get("tenant_id"), str)
        or not user["tenant_id"].strip()
    ):
        return block(
            "tenant_context", "Authenticated user and tenant context required."
        )
    if any(
        key in arguments
        for key in ("tenant_id", "idempotency_key", "verified_approval", "user", "role")
    ):
        return block(
            "argument_validation",
            "Execution context must not be supplied as tool arguments.",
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

    required_error = tool.validate_arguments(arguments)
    if required_error:
        return block("argument_validation", required_error)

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
    if business_action not in {"allow", "block", "escalate"}:
        return block("business_rule", "Unknown business policy decision.")
    approval_matches = False
    reserved_key = isinstance(idempotency_key, str) and idempotency_key.startswith(
        "workflow:"
    )
    if verified_approval is not None or reserved_key:
        if tool.name != "create_purchase_order" or business_action == "block":
            return block(
                "verified_approval",
                "Approval cannot authorize this tool or blocked action.",
            )
        approval_matches = await matches_verified_approval(
            approval=verified_approval,
            arguments=arguments,
            user=user,
            idempotency_key=idempotency_key,
        )
        if not approval_matches:
            return block(
                "verified_approval", "Invalid or mismatched workflow approval."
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
                "Verified workflow approval matches the proposal."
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
