from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId

from app.database.mongodb.connection import MongoDB


class ApprovalError(Exception):
    """Base exception for approval operations."""


class ApprovalNotFoundError(ApprovalError):
    """Raised when an approval request cannot be found."""


class ApprovalPermissionError(ApprovalError):
    """Raised when the user is not allowed to act on an approval."""


class ApprovalStateError(ApprovalError):
    """Raised when an approval is no longer pending."""


class ApprovalService:
    COLLECTION_NAME = "approval_requests"

    @classmethod
    def _collection(cls):
        return MongoDB.get_database()[cls.COLLECTION_NAME]

    @staticmethod
    def _object_id(approval_id: str) -> ObjectId:
        try:
            return ObjectId(approval_id)
        except (InvalidId, TypeError):
            raise ApprovalNotFoundError("Approval request not found.")

    @staticmethod
    def _serialize(document: dict[str, Any]) -> dict[str, Any]:
        document["_id"] = str(document["_id"])
        return document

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
        tenant_id = user.get("tenant_id")
        user_id = user.get("user_id")

        if not tenant_id or not user_id:
            raise ValueError("Authenticated user and tenant are required.")

        if not action or not action.strip():
            raise ValueError("Action is required.")

        if not reason or not reason.strip():
            raise ValueError("Reason is required.")

        if not required_role or not required_role.strip():
            raise ValueError("Required approval role is required.")

        now = datetime.now(timezone.utc)

        document = {
            "tenant_id": tenant_id,
            "requested_by": user_id,
            "requested_by_role": user.get("role"),
            "action": action.strip(),
            "resource": resource,
            "reason": reason.strip(),
            "payload": payload or {},
            "required_role": required_role.strip(),
            "status": "pending",
            "trace_id": trace_id,
            "created_at": now,
            "updated_at": now,
        }

        result = await cls._collection().insert_one(document)
        return str(result.inserted_id)

    @classmethod
    async def get_request(
        cls,
        *,
        approval_id: str,
        user: dict[str, Any],
    ) -> dict[str, Any]:
        tenant_id = user.get("tenant_id")
        if not tenant_id:
            raise ValueError("Authenticated tenant is required.")

        document = await cls._collection().find_one(
            {
                "_id": cls._object_id(approval_id),
                "tenant_id": tenant_id,
            }
        )

        if not document:
            raise ApprovalNotFoundError("Approval request not found.")

        return cls._serialize(document)

    @classmethod
    async def list_requests(
        cls,
        *,
        user: dict[str, Any],
        status: str | None = None,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        tenant_id = user.get("tenant_id")
        if not tenant_id:
            raise ValueError("Authenticated tenant is required.")

        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100.")

        if skip < 0:
            raise ValueError("skip cannot be negative.")

        allowed_statuses = {"pending", "approved", "rejected"}
        if status is not None and status not in allowed_statuses:
            raise ValueError("status must be pending, approved, or rejected.")

        query: dict[str, Any] = {"tenant_id": tenant_id}
        if status:
            query["status"] = status

        cursor = (
            cls._collection().find(query).sort("created_at", -1).skip(skip).limit(limit)
        )

        results = []
        async for document in cursor:
            results.append(cls._serialize(document))

        return results

    @classmethod
    async def list_pending(
        cls,
        *,
        user: dict[str, Any],
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        return await cls.list_requests(
            user=user,
            status="pending",
            limit=limit,
        )

    @classmethod
    async def _transition(
        cls,
        *,
        approval_id: str,
        approver: dict[str, Any],
        target_status: str,
        comment: str | None,
    ) -> dict[str, Any]:
        tenant_id = approver.get("tenant_id")
        approver_id = approver.get("user_id")
        approver_role = approver.get("role")

        if not tenant_id or not approver_id or not approver_role:
            raise ApprovalPermissionError(
                "Authenticated approver identity is required."
            )

        collection = cls._collection()
        object_id = cls._object_id(approval_id)

        request = await collection.find_one(
            {
                "_id": object_id,
                "tenant_id": tenant_id,
            }
        )

        if not request:
            raise ApprovalNotFoundError("Approval request not found.")

        if request.get("status") != "pending":
            raise ApprovalStateError("Approval request is no longer pending.")

        required_role = request.get("required_role", "admin")

        # Admin is the explicit override role. Other users must match
        # the role required by this approval request.
        if approver_role != "admin" and approver_role != required_role:
            raise ApprovalPermissionError(
                f"Role '{required_role}' is required to process this request."
            )

        now = datetime.now(timezone.utc)

        if target_status == "approved":
            update_fields = {
                "status": "approved",
                "approved_by": approver_id,
                "approved_by_role": approver_role,
                "approval_comment": comment,
                "approved_at": now,
                "updated_at": now,
            }
        elif target_status == "rejected":
            update_fields = {
                "status": "rejected",
                "rejected_by": approver_id,
                "rejected_by_role": approver_role,
                "rejection_comment": comment,
                "rejected_at": now,
                "updated_at": now,
            }
        else:
            raise ValueError("Unsupported approval transition.")

        # Atomic compare-and-set prevents two concurrent requests
        # from processing the same pending approval.
        result = await collection.update_one(
            {
                "_id": object_id,
                "tenant_id": tenant_id,
                "status": "pending",
            },
            {"$set": update_fields},
        )

        if result.modified_count != 1:
            raise ApprovalStateError("Approval request is no longer pending.")

        return {
            "approval_id": approval_id,
            "status": target_status,
            "processed_by": approver_id,
            "processed_by_role": approver_role,
            "comment": comment,
            "processed_at": now,
        }

    @classmethod
    async def approve(
        cls,
        *,
        approval_id: str,
        approver: dict[str, Any],
        comment: str | None = None,
    ) -> dict[str, Any]:
        return await cls._transition(
            approval_id=approval_id,
            approver=approver,
            target_status="approved",
            comment=comment,
        )

    @classmethod
    async def reject(
        cls,
        *,
        approval_id: str,
        approver: dict[str, Any],
        comment: str | None = None,
    ) -> dict[str, Any]:
        return await cls._transition(
            approval_id=approval_id,
            approver=approver,
            target_status="rejected",
            comment=comment,
        )


approval_service = ApprovalService()
