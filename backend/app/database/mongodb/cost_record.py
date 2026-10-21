from datetime import datetime, timezone
from typing import Any, Dict, Optional


def build_cost_record(
    *,
    user_id: str,
    tenant_id: Optional[str],
    trace_id: Optional[str],
    cost_type: str,
    cost_data: Dict[str, Any],
) -> Dict[str, Any]:

    return {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "trace_id": trace_id,
        "cost_type": cost_type,
        "cost": cost_data,
        "created_at": datetime.now(timezone.utc),
    }
