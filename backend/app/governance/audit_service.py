from datetime import datetime, timezone
from typing import Any

from app.database.mongodb.collections import Collections


class AuditService:

    @classmethod
    async def record(
        cls,
        *,
        user: dict[str, Any],
        event_type: str,
        action: str,
        resource: str | None = None,
        resource_id: str | None = None,
        outcome: str = "success",
        reason: str | None = None,
        trace_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:

        if not user.get("tenant_id") or not user.get("user_id"):
            raise ValueError(
                "Authenticated user and tenant context are required for audit logging."
            )

        document = {
            "tenant_id": user["tenant_id"],
            "user_id": user["user_id"],
            "user_email": user.get("email"),
            "role": user.get("role"),
            "event_type": event_type,
            "action": action,
            "resource": resource,
            "resource_id": resource_id,
            "outcome": outcome,
            "reason": reason,
            "trace_id": trace_id,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc),
        }

        result = await Collections.audit_logs().insert_one(document)

        return str(result.inserted_id)

    @classmethod
    async def list_events(
        cls,
        *,
        user: dict[str, Any],
        limit: int = 100,
    ) -> list[dict[str, Any]]:

        if not user.get("tenant_id"):
            raise ValueError("Tenant context is required.")

        cursor = (
            Collections.audit_logs()
            .find(
                {
                    "tenant_id": user["tenant_id"],
                }
            )
            .sort(
                "created_at",
                -1,
            )
            .limit(max(1, min(limit, 500)))
        )

        events = []

        async for event in cursor:
            event["_id"] = str(event["_id"])
            events.append(event)

        return events


audit_service = AuditService()
