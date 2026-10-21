import re
from typing import Any, Dict

from app.agents.base.agent_context import AgentContext
from app.agents.base.agent_result import AgentResult
from app.agents.base.base_agent import BaseAgent


class InventoryAgent(BaseAgent):
    """
    SupplyChainIQ Inventory Agent.

    Responsible for answering inventory-related requests
    using registered inventory tools.
    """

    name = "inventory_agent"

    description = "Handles inventory availability and inventory lookup tasks."

    async def run(
        self,
        task: str,
        context: AgentContext,
    ) -> AgentResult:
        """
        Execute an inventory-related task.
        """

        # ==================================================
        # 1. NORMALIZE TASK
        # ==================================================

        task = task.strip()

        # ==================================================
        # 2. VALIDATE TASK
        # ==================================================

        if not task:
            return self.failure(
                message="Inventory task cannot be empty.",
                error="Empty task.",
                context=context,
            )

        # ==================================================
        # 3. GET PRODUCT ID FROM PLANNER ARGUMENTS
        # ==================================================
        #
        # Preferred source:
        #
        #     Planner
        #         ↓
        #     plan["arguments"]
        #         ↓
        #     AgentContext.arguments
        #         ↓
        #     InventoryAgent
        #
        # Example:
        #
        #     {
        #         "product_id": "P1001"
        #     }
        #
        # This is the primary source because the planner
        # has already converted the natural-language request
        # into structured execution parameters.
        # ==================================================

        product_id = context.arguments.get("product_id")

        # ==================================================
        # 4. FALLBACK TO TASK EXTRACTION
        # ==================================================
        #
        # This is important for direct /agents/run requests,
        # where the request may bypass the planner.
        #
        # Example:
        #
        #     POST /api/v1/agents/run
        #
        #     {
        #         "agent_name": "inventory_agent",
        #         "task": "Check inventory for P1001."
        #     }
        #
        # In that case context.arguments may be empty.
        # ==================================================

        if not product_id:
            product_id = self._extract_product_id(task)

        # ==================================================
        # 5. VALIDATE PRODUCT ID
        # ==================================================

        if not product_id:
            return self.failure(
                message=(
                    "I could not determine the product ID "
                    "from the inventory request."
                ),
                error="Missing product_id.",
                context=context,
            )

        # ==================================================
        # 6. NORMALIZE PRODUCT ID
        # ==================================================

        product_id = str(product_id).strip().upper()

        # ==================================================
        # 7. EXECUTE INVENTORY TOOL
        # ==================================================

        try:

            tool_result = await self.execute_tool(
                tool_name="get_inventory",
                arguments={
                    "product_id": product_id,
                },
                context=context,
            )

            # ==================================================
            # 8. RETURN SUCCESSFUL AGENT RESULT
            # ==================================================

            return self.success(
                message=(
                    f"Inventory information retrieved " f"for product {product_id}."
                ),
                result=tool_result,
                context=context,
                tool_calls=[
                    {
                        "tool_name": "get_inventory",
                        "arguments": {
                            "product_id": product_id,
                        },
                    }
                ],
            )

        # ==================================================
        # 9. HANDLE TOOL / BUSINESS FAILURE
        # ==================================================

        except Exception as exc:

            return self.failure(
                message="Inventory agent failed to execute the request.",
                error=str(exc),
                context=context,
            )

    # ==========================================================
    # PRODUCT ID EXTRACTION FALLBACK
    # ==========================================================

    @staticmethod
    def _extract_product_id(task: str) -> str | None:
        """
        Extract a product ID from the task.

        Supported examples:

            P1001
            p1001
            P1001.
            P1001,
            (P1001)
            product P1001
            inventory for P1001
            inventory for product P1001.
        """

        match = re.search(
            r"\bP\d+\b",
            task,
            re.IGNORECASE,
        )

        if not match:
            return None

        return match.group(0).upper()
