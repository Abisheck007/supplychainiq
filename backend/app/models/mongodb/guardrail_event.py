from datetime import datetime, timezone
from typing import Any


def build_guardrail_event(
    *,
    guardrail_type: str,
    check: str,
    action: str,
    allowed: bool,
    reason: str | None,
    trace_id: str | None,
    user_id: str | None,
    tenant_id: str | None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:

    return {
        "guardrail_type": guardrail_type,
        "check": check,
        "action": action,
        "allowed": allowed,
        "reason": reason,
        "trace_id": trace_id,
        "user_id": user_id,
        "tenant_id": tenant_id,
        "metadata": metadata or {},
        "created_at": datetime.now(timezone.utc),
    }
