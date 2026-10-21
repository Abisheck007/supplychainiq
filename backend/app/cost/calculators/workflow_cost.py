from typing import Any, Dict, List


class WorkflowCostCalculator:

    def calculate(
        self,
        *,
        components: List[Dict[str, Any]],
    ) -> Dict[str, Any]:

        total_cost = 0.0

        breakdown = []

        for component in components:

            cost = float(
                component.get(
                    "cost",
                    0.0,
                )
            )

            total_cost += cost

            breakdown.append(
                {
                    "name": component.get(
                        "name",
                        "unknown",
                    ),
                    "type": component.get(
                        "type",
                        "unknown",
                    ),
                    "cost": round(
                        cost,
                        8,
                    ),
                }
            )

        return {
            "component_count": len(components),
            "breakdown": breakdown,
            "total_cost": round(
                total_cost,
                8,
            ),
        }


workflow_cost_calculator = WorkflowCostCalculator()
