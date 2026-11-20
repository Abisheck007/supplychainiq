from __future__ import annotations

from typing import Any, Dict
from app.cost.money import nonnegative_decimal, usd


class InfrastructureCostCalculator:
    def calculate(
        self, *, compute_seconds: float = 0.0,
        compute_rate_per_hour: float = 0.0,
        storage_gb_hours: float = 0.0,
        storage_rate_per_gb_hour: float = 0.0,
    ) -> Dict[str, Any]:
        seconds = nonnegative_decimal(compute_seconds, name="compute_seconds")
        compute_rate = nonnegative_decimal(compute_rate_per_hour, name="compute_rate_per_hour")
        gb_hours = nonnegative_decimal(storage_gb_hours, name="storage_gb_hours")
        storage_rate = nonnegative_decimal(storage_rate_per_gb_hour, name="storage_rate_per_gb_hour")
        compute_cost = (seconds / 3600) * compute_rate
        storage_cost = gb_hours * storage_rate
        return {
            "compute_seconds": float(seconds),
            "compute_cost": usd(compute_cost),
            "storage_gb_hours": float(gb_hours),
            "storage_cost": usd(storage_cost),
            "total_cost": usd(compute_cost + storage_cost),
            "currency": "USD",
            "is_estimate": True,
        }


infrastructure_cost_calculator = InfrastructureCostCalculator()
