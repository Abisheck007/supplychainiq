from datetime import datetime, timezone
from typing import Any

from app.database.mongodb.connection import MongoDB


class AuditService:

    COLLECTION_NAME = "audit_events"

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

        tenant_id = user.get("tenant_id")
        user_id = user.get("user_id")

        document = {
            "tenant_id": tenant_id,
            "user_id": user_id,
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

        database = MongoDB.get_database()

        result = await database[cls.COLLECTION_NAME].insert_one(document)

        return str(result.inserted_id)

    @classmethod
    async def list_events(
        cls,
        *,
        user: dict[str, Any],
        limit: int = 100,
    ) -> list[dict[str, Any]]:

        database = MongoDB.get_database()

        cursor = (
            database[cls.COLLECTION_NAME]
            .find(
                {
                    "tenant_id": user["tenant_id"],
                }
            )
            .sort(
                "created_at",
                -1,
            )
            .limit(limit)
        )

        events = []

        async for event in cursor:

            event["_id"] = str(event["_id"])

            events.append(event)

        return events


audit_service = AuditService()
