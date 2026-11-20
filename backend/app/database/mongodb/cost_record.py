"""Build normalized, tenant-scoped cost records without losing old 'cost' data."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from app.cost.money import nonnegative_decimal, usd


def build_cost_record(
    *, user_id: str, tenant_id: str, trace_id: Optional[str],
    cost_type: str, cost_data: Dict[str, Any], amount_usd: float,
    workflow_id: Optional[str] = None,
    model_name: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    request_hash: Optional[str] = None,
) -> Dict[str, Any]:
    if not tenant_id or not str(tenant_id).strip():
        raise ValueError("tenant_id is required for cost records")
    if not user_id or not str(user_id).strip():
        raise ValueError("user_id is required for cost records")
    if not cost_type or not cost_type.strip():
        raise ValueError("cost_type is required")

    amount = nonnegative_decimal(amount_usd, name="amount_usd")
    document: Dict[str, Any] = {
        "user_id": str(user_id),
        "tenant_id": str(tenant_id),
        "trace_id": trace_id,
        "workflow_id": workflow_id,
        "model_name": model_name,
        "cost_type": cost_type,
        "amount_usd": usd(amount),
        "currency": "USD",
        "is_rollup": cost_type == "workflow",  # workflow is a summary, not new spend
        "cost": cost_data,                # keeps the original nested shape
        "created_at": datetime.now(timezone.utc),
    }
    if idempotency_key is not None:
        if not idempotency_key.strip():
            raise ValueError("idempotency_key cannot be empty")
        document["idempotency_key"] = idempotency_key
        document["request_hash"] = request_hash
    return document
