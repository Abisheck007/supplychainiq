from __future__ import annotations

from typing import Any, Dict
from app.cost.money import nonnegative_decimal, usd


class BudgetManager:
    def check_budget(self, *, estimated_cost: float, budget: float) -> Dict[str, Any]:
        estimate = nonnegative_decimal(estimated_cost, name="estimated_cost")
        ceiling = nonnegative_decimal(budget, name="budget")
        exceeded = estimate > ceiling
        return {
            "budget": usd(ceiling),
            "estimated_cost": usd(estimate),
            "remaining": usd(ceiling - estimate) if not exceeded else -usd(estimate - ceiling),
            "exceeded": exceeded,
            "decision": "BLOCK" if exceeded else "ALLOW",
            "currency": "USD",
            "note": "Advisory calculation; does not enforce a stored tenant budget",
        }


budget_manager = BudgetManager()
