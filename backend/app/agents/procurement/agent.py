from typing import Any

from app.agents.base.agent_context import AgentContext
from app.agents.base.agent_result import AgentResult
from app.agents.base.base_agent import BaseAgent


class ProcurementAgent(BaseAgent):
    """
    Prepares purchase-order proposals.

    Actual purchase-order creation is handled by the
    workflow engine after human approval.
    """

    name = "procurement_agent"

    description = "Prepares purchase-order proposals."

    async def run(
        self,
        task: str,
        context: AgentContext,
    ) -> AgentResult:

        arguments = context.arguments or {}

        supplier_id = arguments.get("supplier_id")
        product_id = arguments.get("product_id")
        quantity = arguments.get("quantity")
        amount = arguments.get("amount")

        if not all([supplier_id, product_id, quantity, amount]):
            return self.failure(
                message="Purchase-order proposal is incomplete.",
                error="Missing procurement arguments.",
                context=context,
            )

        try:
            quantity = int(quantity)
            amount = float(amount)

            if quantity <= 0 or amount <= 0:
                raise ValueError("Quantity and amount must be greater than zero.")

            proposal = {
                "supplier_id": str(supplier_id).strip().upper(),
                "product_id": str(product_id).strip().upper(),
                "quantity": quantity,
                "amount": amount,
                "total_amount": round(quantity * amount, 2),
                "status": "pending_approval",
            }

            return self.success(
                message="Purchase-order proposal prepared successfully.",
                result=proposal,
                context=context,
            )

        except (TypeError, ValueError) as exc:
            return self.failure(
                message="Invalid purchase-order details.",
                error=str(exc),
                context=context,
            )
