from datetime import datetime, timezone
from typing import Any

from bson import ObjectId

from app.database.mongodb.connection import MongoDB
from app.governance.authorization import AuthorizationService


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

        if not user.get("tenant_id") or not user.get("user_id"):
            raise ValueError("Authenticated user and tenant context are required.")

        if required_role not in AuthorizationService.ROLE_LEVELS:
            raise ValueError(f"Unknown required approval role: {required_role}")

        database = MongoDB.get_database()
        now = datetime.now(timezone.utc)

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
            "created_at": now,
            "updated_at": now,
        }

        result = await database[cls.COLLECTION_NAME].insert_one(document)

        return str(result.inserted_id)

    @classmethod
    async def _get_pending_request(
        cls,
        *,
        approval_id: str,
        approver: dict[str, Any],
    ) -> dict[str, Any]:

        if not ObjectId.is_valid(approval_id):
            raise ValueError("Invalid approval request ID.")

        if not approver.get("tenant_id") or not approver.get("user_id"):
            raise ValueError("Authenticated approver and tenant context are required.")

        AuthorizationService.require_permission(approver, "approval.approve")
        database = MongoDB.get_database()

        request = await database[cls.COLLECTION_NAME].find_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": approver["tenant_id"],
            }
        )

        if not request:
            raise ValueError("Approval request not found.")

        if request.get("status") != "pending":
            raise ValueError("Approval request is no longer pending.")

        required_role = request.get("required_role", "admin")

        if not AuthorizationService.has_role(approver, required_role):
            raise PermissionError(
                f"Role '{approver.get('role')}' cannot approve this request. "
                f"Required role: '{required_role}'."
            )

        return request

    @classmethod
    async def approve(
        cls,
        *,
        approval_id: str,
        approver: dict[str, Any],
        comment: str | None = None,
    ) -> dict[str, Any]:

        request = await cls._get_pending_request(
            approval_id=approval_id,
            approver=approver,
        )

        database = MongoDB.get_database()
        now = datetime.now(timezone.utc)

        result = await database[cls.COLLECTION_NAME].update_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": approver["tenant_id"],
                "status": "pending",
                "required_role": request.get("required_role", "admin"),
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

        if result.modified_count != 1:
            raise ValueError("Approval request was already processed by another user.")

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

        request = await cls._get_pending_request(
            approval_id=approval_id,
            approver=approver,
        )

        database = MongoDB.get_database()
        now = datetime.now(timezone.utc)

        result = await database[cls.COLLECTION_NAME].update_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": approver["tenant_id"],
                "status": "pending",
                "required_role": request.get("required_role", "admin"),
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

        if result.modified_count != 1:
            raise ValueError("Approval request was already processed by another user.")

        return {
            "approval_id": approval_id,
            "status": "rejected",
            "rejected_by": approver["user_id"],
            "rejected_at": now,
        }

    @classmethod
    async def list_requests(
        cls,
        *,
        user: dict[str, Any],
        status: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:

        if not user.get("tenant_id"):
            raise ValueError("Tenant context is required.")

        allowed_statuses = {"pending", "approved", "rejected"}

        if status and status not in allowed_statuses:
            raise ValueError("Invalid approval status filter.")

        query = {
            "tenant_id": user["tenant_id"],
        }

        if status:
            query["status"] = status

        database = MongoDB.get_database()

        cursor = (
            database[cls.COLLECTION_NAME]
            .find(query)
            .sort("created_at", -1)
            .skip(max(0, skip))
            .limit(max(1, min(limit, 500)))
        )

        requests = []

        async for item in cursor:
            item["_id"] = str(item["_id"])
            requests.append(item)

        return requests

    @classmethod
    async def list_pending(
        cls,
        *,
        user: dict[str, Any],
        limit: int = 100,
    ) -> list[dict[str, Any]]:

        if not user.get("tenant_id"):
            raise ValueError("Tenant context is required.")

        database = MongoDB.get_database()

        cursor = (
            database[cls.COLLECTION_NAME]
            .find(
                {
                    "tenant_id": user["tenant_id"],
                    "status": "pending",
                }
            )
            .sort("created_at", -1)
            .limit(max(1, min(limit, 500)))
        )

        requests = []

        async for item in cursor:
            item["_id"] = str(item["_id"])
            requests.append(item)

        return requests

    @classmethod
    async def get_approved_request(
        cls,
        *,
        approval_id: str,
        tenant_id: str,
    ) -> dict[str, Any] | None:

        if not ObjectId.is_valid(approval_id):
            raise ValueError("Invalid approval request ID.")

        if not tenant_id:
            raise ValueError("Tenant context is required.")

        database = MongoDB.get_database()

        request = await database[cls.COLLECTION_NAME].find_one(
            {
                "_id": ObjectId(approval_id),
                "tenant_id": tenant_id,
                "status": "approved",
            }
        )

        if not request:
            return None

        request["_id"] = str(request["_id"])

        return request


approval_service = ApprovalService()
