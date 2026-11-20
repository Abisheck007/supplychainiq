from __future__ import annotations

from typing import Any, Dict, List
from app.cost.money import nonnegative_decimal
from app.observability.tracing import get_current_trace_id, span


class CostOptimizer:
    def choose_model(
        self, *, candidates: List[Dict[str, Any]],
        max_cost: float | None = None,
    ) -> Dict[str, Any]:
        if not candidates:
            raise ValueError("At least one candidate model is required")
        ceiling = None if max_cost is None else nonnegative_decimal(max_cost, name="max_cost")
        checked = []
        for index, candidate in enumerate(candidates):
            if not isinstance(candidate, dict):
                raise ValueError(f"candidates[{index}] must be an object")
            model = candidate.get("model_name") or candidate.get("model")
            if not isinstance(model, str) or not model.strip():
                raise ValueError(f"candidates[{index}] needs model_name or model")
            if "estimated_cost" not in candidate:
                raise ValueError(f"candidates[{index}].estimated_cost is required")
            amount = nonnegative_decimal(candidate["estimated_cost"], name=f"candidates[{index}].estimated_cost")
            checked.append((amount, candidate))

        with span("supplychain.cost.optimize", {
            "cost.type": "model_optimization",
            "cost.candidate_count": len(checked),
            "cost.max_cost": max_cost,
            "supplychain.trace_id": get_current_trace_id(),
        }) as current_span:
            eligible = [(price, candidate) for price, candidate in checked
                        if ceiling is None or price <= ceiling]
            if not eligible:
                current_span.set_attribute("cost.optimization.status", "no_valid_candidate")
                return {"selected": False, "reason": "No model satisfies the cost constraint"}
            price, candidate = min(eligible, key=lambda pair: pair[0])
            current_span.set_attribute("cost.optimization.status", "success")
            current_span.set_attribute("cost.selected_model", candidate.get("model_name") or candidate.get("model"))
            current_span.set_attribute("cost.selected_estimated_cost", str(price))
            return {"selected": True, "model": candidate}


cost_optimizer = CostOptimizer()
