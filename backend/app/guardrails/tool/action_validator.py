from typing import Any

from app.guardrails.policies.business_rules import (
    BusinessRules,
)


class ToolActionValidator:
    """
    Evaluates whether a tool action is safe according to
    SupplyChainIQ business policies.
    """

    @staticmethod
    def validate(
        tool_name: str,
        arguments: dict[str, Any],
    ):

        return BusinessRules.evaluate(
            tool_name=tool_name,
            arguments=arguments,
        )
