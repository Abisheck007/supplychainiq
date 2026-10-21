from typing import Any, Dict


class InfrastructureCostCalculator:

    def calculate(
        self,
        *,
        compute_seconds: float = 0.0,
        compute_rate_per_hour: float = 0.0,
        storage_gb_hours: float = 0.0,
        storage_rate_per_gb_hour: float = 0.0,
    ) -> Dict[str, Any]:

        compute_cost = (compute_seconds / 3600) * compute_rate_per_hour

        storage_cost = storage_gb_hours * storage_rate_per_gb_hour

        total_cost = compute_cost + storage_cost

        return {
            "compute_seconds": compute_seconds,
            "compute_cost": round(
                compute_cost,
                8,
            ),
            "storage_gb_hours": storage_gb_hours,
            "storage_cost": round(
                storage_cost,
                8,
            ),
            "total_cost": round(
                total_cost,
                8,
            ),
        }


infrastructure_cost_calculator = InfrastructureCostCalculator()
