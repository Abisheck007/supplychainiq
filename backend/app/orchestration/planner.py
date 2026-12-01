import re
from typing import Any, Dict


class PlanningError(Exception):
    """
    Raised when the planner cannot understand a request.
    """

    pass


class Planner:
    """
    Converts a natural-language supply-chain request
    into an executable agent plan.
    """

    def plan(
        self,
        task: str,
        metadata: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:

        task = (task or "").strip()

        if not task:
            raise PlanningError("Task cannot be empty.")

        metadata = metadata or {}

        normalized_task = task.lower()

        # --------------------------------------------------
        # Inventory intent
        # --------------------------------------------------

        inventory_keywords = [
            "inventory",
            "stock",
            "stock level",
            "available quantity",
            "quantity",
        ]

        if any(keyword in normalized_task for keyword in inventory_keywords):

            product_id = self._extract_product_id(task)

            if not product_id:
                product_id = metadata.get("product_id")

            if not product_id:
                raise PlanningError(
                    "Could not determine product_id " "from the inventory request."
                )

            return {
                "intent": "inventory_lookup",
                "agent_name": "inventory_agent",
                "task": task,
                "arguments": {
                    "product_id": product_id,
                },
            }

        # --------------------------------------------------
        # Supplier intent
        # --------------------------------------------------

        supplier_keywords = [
            "supplier",
            "vendor",
            "supplier information",
            "supplier details",
        ]

        if any(keyword in normalized_task for keyword in supplier_keywords):

            supplier_id = self._extract_supplier_id(task)

            if not supplier_id:
                supplier_id = metadata.get("supplier_id")

            if not supplier_id:
                raise PlanningError(
                    "Could not determine supplier_id " "from the supplier request."
                )

            return {
                "intent": "supplier_lookup",
                "agent_name": "supplier_agent",
                "task": task,
                "arguments": {
                    "supplier_id": supplier_id,
                },
            }

        # --------------------------------------------------
        # Unsupported intent
        # --------------------------------------------------

        raise PlanningError(
            "Unable to determine the appropriate "
            "SupplyChainIQ agent for this request."
        )

    # ------------------------------------------------------
    # Product ID extraction
    # ------------------------------------------------------

    @staticmethod
    def _extract_product_id(
        task: str,
    ) -> str | None:

        match = re.search(
            r"\bP\d+\b",
            task,
            re.IGNORECASE,
        )

        if not match:
            return None

        return match.group(0).upper()

    # ------------------------------------------------------
    # Supplier ID extraction
    # ------------------------------------------------------

    @staticmethod
    def _extract_supplier_id(
        task: str,
    ) -> str | None:

        match = re.search(
            r"(?<![\w-])SUP-?\d+(?![\w-])",
            task,
            re.IGNORECASE | re.ASCII,
        )

        if not match:
            return None

        return match.group(0).upper()


planner = Planner()
