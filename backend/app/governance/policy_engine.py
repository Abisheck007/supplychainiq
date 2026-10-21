from typing import Any


class PolicyDecision:
    def __init__(
        self,
        allowed: bool,
        decision: str,
        reason: str,
        policy: str,
        metadata: dict[str, Any] | None = None,
    ):
        self.allowed = allowed
        self.decision = decision
        self.reason = reason
        self.policy = policy
        self.metadata = metadata or {}

    def to_dict(self) -> dict[str, Any]:

        return {
            "allowed": self.allowed,
            "decision": self.decision,
            "reason": self.reason,
            "policy": self.policy,
            "metadata": self.metadata,
        }


class PolicyEngine:
    """
    Enterprise governance policy engine.

    Decisions:
        allow
        deny
        approval_required
    """

    @staticmethod
    def evaluate(
        *,
        user: dict[str, Any],
        action: str,
        resource: str | None = None,
        amount: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> PolicyDecision:

        role = user.get("role")
        metadata = metadata or {}

        # -----------------------------------------------------
        # ADMIN
        # -----------------------------------------------------

        if role == "admin":

            return PolicyDecision(
                allowed=True,
                decision="allow",
                reason="Administrator policy allows this action.",
                policy="admin_access",
            )

        # -----------------------------------------------------
        # PROCUREMENT
        # -----------------------------------------------------

        if action == "create_purchase_order":

            if amount is None or amount <= 0:

                return PolicyDecision(
                    allowed=False,
                    decision="deny",
                    reason="Purchase order amount must be greater than zero.",
                    policy="procurement_amount_validation",
                )

            if amount > 100000:

                return PolicyDecision(
                    allowed=False,
                    decision="deny",
                    reason="Purchase order exceeds enterprise policy limit.",
                    policy="procurement_maximum_limit",
                    metadata={
                        "amount": amount,
                    },
                )

            if amount > 25000:

                return PolicyDecision(
                    allowed=False,
                    decision="approval_required",
                    reason="Purchase order requires management approval.",
                    policy="procurement_approval_policy",
                    metadata={
                        "amount": amount,
                        "approval_required": True,
                    },
                )

        # -----------------------------------------------------
        # DESTRUCTIVE ACTIONS
        # -----------------------------------------------------

        destructive_actions = {
            "cancel_purchase_order",
            "delete_supplier",
            "delete_inventory",
            "delete_shipment",
        }

        if action in destructive_actions:

            return PolicyDecision(
                allowed=False,
                decision="approval_required",
                reason="Destructive action requires human approval.",
                policy="destructive_action_policy",
                metadata={
                    "approval_required": True,
                },
            )

        # -----------------------------------------------------
        # DEFAULT
        # -----------------------------------------------------

        return PolicyDecision(
            allowed=True,
            decision="allow",
            reason="No policy restriction matched.",
            policy="default_policy",
        )


policy_engine = PolicyEngine()
