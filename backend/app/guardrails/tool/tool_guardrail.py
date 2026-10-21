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


async def run_tool_guardrail(
    tool: ToolDefinition,
    arguments: dict[str, Any],
    user: dict[str, Any],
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

    if business_action == "block":
        guardrail_action = GuardrailAction.BLOCK
        allowed = False

    elif business_action == "escalate":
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
            reason=business_result.reason,
            metadata={
                "tool_name": tool.name,
                **business_result.metadata,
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

    if business_action == "escalate":
        record_guardrail_escalation(
            guardrail_type="tool",
            check="business_rule",
        )
        return "approval_required", results

    return True, results
