from datetime import datetime, timezone
from typing import Any

from bson import ObjectId

from app.database.mongodb.connection import MongoDB


class ApprovalService:

    COLLECTION_NAME = "approval_requests"

    @classmethod
    async def create_request(
        cls,
        *,
        user: dict[str, Any],
        action: str,
        resource: str | None,
        reason: str,
        payload: dict[str, Any] | None = None,
        required_role: str = "admin",
        trace_id: str | None = None,
    ) -> str:

        database = MongoDB.get_database()

        document = {
            "tenant_id": user["tenant_id"],
            "requested_by": user["user_id"],
            "requested_by_role": user.get("role"),
            "action": action,
            "resource": resource,
            "reason": reason,
            "payload": payload or {},
            "required_role": required_role,
            "status": "pending",
            "trace_id": trace_id,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }

        result = await database[cls.COLLECTION_NAME].insert_one(document)

        return str(result.inserted_id)

    @classmethod
    async def approve(
        cls,
        *,
        approval_id: str,
        approver: dict[str, Any],
        comment: str | None = None,
    ) -> dict[str, Any]:

        database = MongoDB.get_database()

        request = await database[cls.COLLECTION_NAME].find_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": approver["tenant_id"],
            }
        )

        if not request:
            raise ValueError("Approval request not found.")

        if request["status"] != "pending":
            raise ValueError("Approval request is no longer pending.")

        now = datetime.now(timezone.utc)

        await database[cls.COLLECTION_NAME].update_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": approver["tenant_id"],
            },
            {
                "$set": {
                    "status": "approved",
                    "approved_by": approver["user_id"],
                    "approved_by_role": approver.get("role"),
                    "approval_comment": comment,
                    "approved_at": now,
                    "updated_at": now,
                }
            },
        )

        return {
            "approval_id": approval_id,
            "status": "approved",
            "approved_by": approver["user_id"],
            "approved_at": now,
        }

    @classmethod
    async def reject(
        cls,
        *,
        approval_id: str,
        approver: dict[str, Any],
        comment: str | None = None,
    ) -> dict[str, Any]:

        database = MongoDB.get_database()

        request = await database[cls.COLLECTION_NAME].find_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": approver["tenant_id"],
            }
        )

        if not request:
            raise ValueError("Approval request not found.")

        if request["status"] != "pending":
            raise ValueError("Approval request is no longer pending.")

        now = datetime.now(timezone.utc)

        await database[cls.COLLECTION_NAME].update_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": approver["tenant_id"],
            },
            {
                "$set": {
                    "status": "rejected",
                    "rejected_by": approver["user_id"],
                    "rejected_by_role": approver.get("role"),
                    "rejection_comment": comment,
                    "rejected_at": now,
                    "updated_at": now,
                }
            },
        )

        return {
            "approval_id": approval_id,
            "status": "rejected",
            "rejected_by": approver["user_id"],
            "rejected_at": now,
        }

    @classmethod
    async def list_pending(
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
                    "status": "pending",
                }
            )
            .sort(
                "created_at",
                -1,
            )
            .limit(limit)
        )

        requests = []

        async for item in cursor:

            item["_id"] = str(item["_id"])

            requests.append(item)

        return requests


approval_service = ApprovalService()
