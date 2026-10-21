from typing import Any

from app.database.mongodb.collections import Collections
from app.models.mongodb.audit import build_audit_document


class AuditService:
    """
    Central service for enterprise audit logging.
    """

    @staticmethod
    async def log(
        *,
        action: str,
        user_id: str | None,
        tenant_id: str | None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        status: str = "success",
        details: dict[str, Any] | None = None,
        trace_id: str | None = None,
    ) -> None:

        document = build_audit_document(
            action=action,
            user_id=user_id,
            tenant_id=tenant_id,
            resource_type=resource_type,
            resource_id=resource_id,
            status=status,
            details=details,
            trace_id=trace_id,
        )

        await Collections.audit_logs().insert_one(document)
