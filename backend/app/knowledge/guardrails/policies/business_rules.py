from decimal import Decimal
import math
from typing import Any

from app.guardrails.policies.risk_thresholds import (
    PROCUREMENT_AUTO_APPROVAL_LIMIT,
    PROCUREMENT_MANAGER_APPROVAL_LIMIT,
    PROCUREMENT_EXECUTIVE_APPROVAL_LIMIT,
    MAX_AUTO_STOCK_ADJUSTMENT,
    DESTRUCTIVE_ACTIONS,
)


class BusinessRuleResult:
    def __init__(
        self,
        allowed: bool,
        action: str,
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
    ):
        self.allowed = allowed
        self.action = action
        self.reason = reason
        self.metadata = metadata or {}


class BusinessRules:
    """
    Centralized SupplyChainIQ business rules.

    These rules determine whether a tool action can proceed
    automatically, requires approval, or must be blocked.
    """

    @staticmethod
    def evaluate(
        tool_name: str,
        arguments: dict[str, Any],
    ) -> BusinessRuleResult:

        # --------------------------------------------------
        # Purchase Order
        # --------------------------------------------------

        if tool_name == "create_purchase_order":

            unit_amount = arguments.get("amount")
            quantity = arguments.get("quantity")
            try:
                valid = (
                    type(unit_amount) in (int, float)
                    and math.isfinite(unit_amount)
                    and unit_amount > 0
                    and type(quantity) is int
                    and quantity > 0
                )
            except OverflowError:
                valid = False
            if not valid:
                return BusinessRuleResult(
                    allowed=False,
                    action="block",
                    reason="Purchase order amount must be greater than zero.",
                )

            # The procurement agent calculates total_amount = quantity * amount.
            # Compare the unrounded total so rounding cannot lower the policy tier.
            amount = Decimal(str(unit_amount)) * quantity
            # Use a string for lossless, JSON/Mongo-compatible policy metadata.
            total_metadata = {"amount": unit_amount, "total_amount": str(amount)}

            if amount <= PROCUREMENT_AUTO_APPROVAL_LIMIT:

                return BusinessRuleResult(
                    allowed=True,
                    action="allow",
                    reason="Purchase order is within automatic approval limit.",
                    metadata={
                        **total_metadata,
                        "approval_required": False,
                    },
                )

            if amount <= PROCUREMENT_MANAGER_APPROVAL_LIMIT:

                return BusinessRuleResult(
                    allowed=True,
                    action="escalate",
                    reason="Manager approval required.",
                    metadata={
                        **total_metadata,
                        "approval_required": True,
                        "approval_level": "manager",
                    },
                )

            if amount <= PROCUREMENT_EXECUTIVE_APPROVAL_LIMIT:

                return BusinessRuleResult(
                    allowed=True,
                    action="escalate",
                    reason="Executive approval required.",
                    metadata={
                        **total_metadata,
                        "approval_required": True,
                        "approval_level": "executive",
                    },
                )

            return BusinessRuleResult(
                allowed=False,
                action="block",
                reason=(
                    "Purchase order exceeds the maximum "
                    "automatic enterprise approval threshold."
                ),
                metadata={
                    **total_metadata,
                    "approval_required": True,
                },
            )

        # --------------------------------------------------
        # Inventory adjustment
        # --------------------------------------------------

        if tool_name == "adjust_inventory":

            quantity = abs(int(arguments.get("quantity", 0)))

            if quantity > MAX_AUTO_STOCK_ADJUSTMENT:

                return BusinessRuleResult(
                    allowed=True,
                    action="escalate",
                    reason="Large inventory adjustment requires approval.",
                    metadata={
                        "quantity": quantity,
                        "approval_required": True,
                    },
                )

            return BusinessRuleResult(
                allowed=True,
                action="allow",
                reason="Inventory adjustment is within allowed limit.",
            )

        # --------------------------------------------------
        # Destructive actions
        # --------------------------------------------------

        if tool_name in DESTRUCTIVE_ACTIONS:

            return BusinessRuleResult(
                allowed=True,
                action="escalate",
                reason=(
                    "Destructive enterprise action requires " "explicit human approval."
                ),
                metadata={
                    "approval_required": True,
                },
            )

        # --------------------------------------------------
        # Default
        # --------------------------------------------------

        return BusinessRuleResult(
            allowed=True,
            action="allow",
            reason="No additional business restriction matched.",
        )
