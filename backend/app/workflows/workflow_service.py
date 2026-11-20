from datetime import datetime, timezone
from typing import Any

from app.database.mongodb.collections import Collections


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
    ) -> bool:

        updates = {
            **updates,
            "updated_at": datetime.now(timezone.utc),
        }

        result = await Collections.workflows().update_one(
            {
                "workflow_id": workflow_id,
                "tenant_id": tenant_id,
            },
            {
                "$set": updates,
            },
        )

        return result.matched_count == 1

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
