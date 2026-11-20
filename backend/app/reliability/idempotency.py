"""
MongoDB-backed idempotency support for SupplyChainIQ.

Used to prevent duplicate execution of operations such as:

- Purchase order creation
- Inventory adjustments
- Shipment operations
- Other state-changing workflows
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pymongo.errors import DuplicateKeyError

from app.database.mongodb.connection import MongoDB


class IdempotencyConflictError(Exception):
    """
    Raised when an idempotency key is already associated
    with an operation that is currently processing.
    """

    pass


class IdempotencyStore:
    """
    MongoDB-backed idempotency store.
    """

    COLLECTION_NAME = "idempotency_records"

    @classmethod
    async def create_record(
        cls,
        *,
        tenant_id: str,
        idempotency_key: str,
        operation: str,
        request_hash: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        if not tenant_id:
            raise ValueError("tenant_id is required.")

        if not idempotency_key:
            raise ValueError("idempotency_key is required.")

        if not operation:
            raise ValueError("operation is required.")

        database = MongoDB.get_database()

        now = datetime.now(timezone.utc)

        document = {
            "tenant_id": tenant_id,
            "idempotency_key": idempotency_key,
            "operation": operation,
            "request_hash": request_hash,
            "status": "processing",
            "response": None,
            "error": None,
            "metadata": metadata or {},
            "created_at": now,
            "updated_at": now,
        }

        try:

            result = await database[cls.COLLECTION_NAME].insert_one(document)

            return {
                "record_id": str(result.inserted_id),
                "status": "processing",
                "is_new": True,
                "response": None,
            }

        except DuplicateKeyError as exc:

            existing = await database[cls.COLLECTION_NAME].find_one(
                {
                    "tenant_id": tenant_id,
                    "idempotency_key": idempotency_key,
                }
            )

            if existing is None:
                raise IdempotencyConflictError(
                    "Idempotency conflict occurred."
                ) from exc

            existing_request_hash = existing.get("request_hash")

            # Same idempotency key with different request
            # payload must never reuse the previous result.
            if (
                request_hash is not None
                and existing_request_hash is not None
                and request_hash != existing_request_hash
            ):
                raise IdempotencyConflictError(
                    "Idempotency key was already used with "
                    "a different request payload."
                ) from exc

            status = existing.get("status")

            # Already completed:
            # caller can safely reuse the previous response.
            if status == "completed":

                return {
                    "record_id": str(existing["_id"]),
                    "status": "completed",
                    "is_new": False,
                    "response": existing.get("response"),
                }

            # Previous attempt is still running.
            if status == "processing":

                raise IdempotencyConflictError(
                    "An operation with this idempotency key "
                    "is already being processed."
                ) from exc

            # Failed records can be retried.

            # Failed records can be retried, but only one
            # concurrent request may claim the failed record.
            if status == "failed":

                retry_result = await database[cls.COLLECTION_NAME].update_one(
                    {
                        "_id": existing["_id"],
                        "tenant_id": tenant_id,
                        "idempotency_key": idempotency_key,
                        "status": "failed",
                    },
                    {
                        "$set": {
                            "status": "processing",
                            "error": None,
                            "response": None,
                            "request_hash": request_hash,
                            "updated_at": now,
                        }
                    },
                )

                if retry_result.modified_count != 1:
                    raise IdempotencyConflictError(
                        "The previous operation is already being retried."
                    )

                return {
                    "record_id": str(existing["_id"]),
                    "status": "processing",
                    "is_new": False,
                    "response": None,
                }

            raise IdempotencyConflictError(
                "Idempotency record is in an unexpected state."
            ) from exc

    @classmethod
    async def complete(
        cls,
        *,
        tenant_id: str,
        idempotency_key: str,
        response: Any,
    ) -> bool:

        database = MongoDB.get_database()

        result = await database[cls.COLLECTION_NAME].update_one(
            {
                "tenant_id": tenant_id,
                "idempotency_key": idempotency_key,
                "status": "processing",
            },
            {
                "$set": {
                    "status": "completed",
                    "response": response,
                    "error": None,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        return result.modified_count == 1

    @classmethod
    async def fail(
        cls,
        *,
        tenant_id: str,
        idempotency_key: str,
        error: str,
    ) -> bool:

        database = MongoDB.get_database()

        result = await database[cls.COLLECTION_NAME].update_one(
            {
                "tenant_id": tenant_id,
                "idempotency_key": idempotency_key,
                "status": "processing",
            },
            {
                "$set": {
                    "status": "failed",
                    "error": error,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        return result.modified_count == 1

    @classmethod
    async def fail(
        cls,
        *,
        tenant_id: str,
        idempotency_key: str,
        error: str,
    ) -> bool:

        database = MongoDB.get_database()

        result = await database[cls.COLLECTION_NAME].update_one(
            {
                "tenant_id": tenant_id,
                "idempotency_key": idempotency_key,
                "status": "processing",
            },
            {
                "$set": {
                    "status": "failed",
                    "error": error,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        return result.modified_count == 1

    @classmethod
    async def fail(
        cls,
        *,
        tenant_id: str,
        idempotency_key: str,
        error: str,
    ) -> bool:

        database = MongoDB.get_database()

        result = await database[cls.COLLECTION_NAME].update_one(
            {
                "tenant_id": tenant_id,
                "idempotency_key": idempotency_key,
            },
            {
                "$set": {
                    "status": "failed",
                    "error": error,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        return result.modified_count > 0

    @classmethod
    async def get_record(
        cls,
        *,
        tenant_id: str,
        idempotency_key: str,
    ) -> dict[str, Any] | None:

        database = MongoDB.get_database()

        document = await database[cls.COLLECTION_NAME].find_one(
            {
                "tenant_id": tenant_id,
                "idempotency_key": idempotency_key,
            }
        )

        if document is None:
            return None

        document["_id"] = str(document["_id"])

        return document


idempotency_store = IdempotencyStore()
