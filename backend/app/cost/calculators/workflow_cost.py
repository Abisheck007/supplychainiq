from __future__ import annotations

from typing import Any, Dict, List
from app.cost.money import nonnegative_decimal, usd


class WorkflowCostCalculator:
    def calculate(self, *, components: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not components:
            raise ValueError("At least one workflow cost component is required")
        total = nonnegative_decimal(0)
        breakdown = []
        for index, component in enumerate(components):
            if not isinstance(component, dict):
                raise ValueError(f"components[{index}] must be an object")
            name = component.get("name")
            kind = component.get("type")
            if not isinstance(name, str) or not name.strip():
                raise ValueError(f"components[{index}].name is required")
            if not isinstance(kind, str) or not kind.strip():
                raise ValueError(f"components[{index}].type is required")
            if "cost" not in component:
                raise ValueError(f"components[{index}].cost is required")
            amount = nonnegative_decimal(component["cost"], name=f"components[{index}].cost")
            total += amount
            breakdown.append({"name": name.strip(), "type": kind.strip(), "cost": usd(amount)})
        return {
            "component_count": len(components),
            "breakdown": breakdown,
            "total_cost": usd(total),
            "currency": "USD",
            "is_rollup": True,  # do not add to direct LLM/tool spend totals
        }


workflow_cost_calculator = WorkflowCostCalculator()
