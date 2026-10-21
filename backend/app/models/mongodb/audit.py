from datetime import datetime, timezone
from typing import Any


def build_audit_document(
    *,
    action: str,
    user_id: str | None,
    tenant_id: str | None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    status: str = "success",
    details: dict[str, Any] | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:

    return {
        "action": action,
        "user_id": user_id,
        "tenant_id": tenant_id,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "status": status,
        "details": details or {},
        "trace_id": trace_id,
        "created_at": datetime.now(timezone.utc),
    }
