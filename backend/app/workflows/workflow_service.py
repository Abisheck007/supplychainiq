import logging
from datetime import datetime, timezone
from typing import Any

from app.database.mongodb.collections import Collections
from app.observability.metrics import record_workflow_success, record_workflow_failure

logger = logging.getLogger(__name__)


class WorkflowService:

    @staticmethod
    async def create(document: dict[str, Any]) -> str:

        now = datetime.now(timezone.utc)

        document["created_at"] = now
        document["updated_at"] = now

        result = await Collections.workflows().insert_one(document)

        return str(result.inserted_id)

    @staticmethod
    async def get(
        workflow_id: str,
        tenant_id: str,
    ) -> dict[str, Any] | None:

        document = await Collections.workflows().find_one(
            {
                "workflow_id": workflow_id,
                "tenant_id": tenant_id,
            }
        )

        if not document:
            return None

        document["_id"] = str(document["_id"])

        return document

    @staticmethod
    async def update(
        workflow_id: str,
        tenant_id: str,
        updates: dict[str, Any],
        *,
        expected_status: str | None = None,
    ) -> bool:

        updates = {
            **updates,
            "updated_at": datetime.now(timezone.utc),
        }

        query = {"workflow_id": workflow_id, "tenant_id": tenant_id}
        if expected_status is not None:
            query["status"] = expected_status
        result = await Collections.workflows().update_one(
            query,
            {
                "$set": updates,
            },
        )

        return result.matched_count == 1

    @staticmethod
    async def transition_terminal(
        workflow_id: str,
        tenant_id: str,
        *,
        expected_statuses: tuple[str, ...],
        updates: dict[str, Any],
    ) -> bool:
        """Persist terminal state atomically, then emit best-effort telemetry.

        A concurrent/replayed request that loses the compare-and-set cannot
        increment the counter. A crash after the write may lose a metric;
        MongoDB remains the authoritative execution ledger.
        """
        status = updates.get("status")
        allowed = {
            "failed": {"running"},
            "completed": {"approved", "waiting_for_approval"},
        }
        if (
            status not in allowed
            or not expected_statuses
            or not set(expected_statuses) <= allowed[status]
        ):
            raise ValueError("Invalid terminal workflow transition")
        if {
            "tenant_id",
            "workflow_id",
            "created_at",
            "workflow_name",
            "_id",
        } & updates.keys():
            raise ValueError("Workflow identity cannot be changed")
        now = datetime.now(timezone.utc)
        previous = await Collections.workflows().find_one_and_update(
            {
                "workflow_id": workflow_id,
                "tenant_id": tenant_id,
                "status": {"$in": list(expected_statuses)},
            },
            {"$set": {**updates, "updated_at": now}},
            # Default return_document is BEFORE; need the original created_at.
        )
        if previous is None:
            return False

        duration_ms = None
        created = previous.get("created_at")
        if isinstance(created, datetime):
            if created.tzinfo is None:
                # MongoDB commonly returns naive UTC datetimes.
                created = created.replace(tzinfo=timezone.utc)
            if created <= now:
                duration_ms = (now - created).total_seconds() * 1000
        # Use a fixed registered workflow name, not an unbounded user label.
        if previous.get("workflow_name") == "purchase_replenishment":
            try:
                record = (
                    record_workflow_success
                    if status == "completed"
                    else record_workflow_failure
                )
                record(workflow_name="purchase_replenishment", duration_ms=duration_ms)
            except Exception:
                logger.warning("Terminal workflow metric recording failed")
        return True

    @staticmethod
    async def get_by_approval_id(
        approval_id: str,
        tenant_id: str,
    ) -> dict[str, Any] | None:

        document = await Collections.workflows().find_one(
            {
                "approval_id": approval_id,
                "tenant_id": tenant_id,
            }
        )

        if not document:
            return None

        document["_id"] = str(document["_id"])

        return document

    @staticmethod
    async def update_by_approval_id(
        approval_id: str,
        tenant_id: str,
        expected_status: str,
        updates: dict[str, Any],
    ) -> bool:

        updates = {
            **updates,
            "updated_at": datetime.now(timezone.utc),
        }

        result = await Collections.workflows().update_one(
            {
                "approval_id": approval_id,
                "tenant_id": tenant_id,
                "status": expected_status,
            },
            {
                "$set": updates,
            },
        )

        return result.modified_count == 1

    @staticmethod
    async def list(
        tenant_id: str,
        limit: int = 20,
    ) -> list[dict[str, Any]]:

        cursor = (
            Collections.workflows()
            .find({"tenant_id": tenant_id})
            .sort("created_at", -1)
            .limit(limit)
        )

        workflows = []

        async for document in cursor:
            document["_id"] = str(document["_id"])
            workflows.append(document)

        return workflows


workflow_service = WorkflowService()
