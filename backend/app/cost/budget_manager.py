from typing import Any, Dict


class BudgetManager:

    def check_budget(
        self,
        *,
        estimated_cost: float,
        budget: float,
    ) -> Dict[str, Any]:

        remaining = budget - estimated_cost

        exceeded = estimated_cost > budget

        return {
            "budget": round(
                budget,
                8,
            ),
            "estimated_cost": round(
                estimated_cost,
                8,
            ),
            "remaining": round(
                remaining,
                8,
            ),
            "exceeded": exceeded,
            "decision": ("BLOCK" if exceeded else "ALLOW"),
        }


budget_manager = BudgetManager()
