from datetime import datetime, timezone
from typing import Any

from bson import ObjectId

from app.database.mongodb.collections import Collections


class UserRepository:
    """
    Repository responsible for all MongoDB user operations.
    """

    @staticmethod
    async def create(user_data: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc)

        user_data["created_at"] = now
        user_data["updated_at"] = now

        result = await Collections.users().insert_one(user_data)

        created_user = await Collections.users().find_one({"_id": result.inserted_id})

        if not created_user:
            raise RuntimeError("Failed to retrieve created user")

        return created_user

    @staticmethod
    async def find_by_id(
        user_id: str,
        tenant_id: str | None = None,
    ) -> dict[str, Any] | None:

        if not ObjectId.is_valid(user_id):
            return None

        query: dict[str, Any] = {"_id": ObjectId(user_id)}

        if tenant_id:
            query["tenant_id"] = tenant_id

        return await Collections.users().find_one(query)

    @staticmethod
    async def find_by_email(
        email: str,
        tenant_id: str,
    ) -> dict[str, Any] | None:

        return await Collections.users().find_one(
            {
                "email": email.lower(),
                "tenant_id": tenant_id,
            }
        )

    @staticmethod
    async def email_exists(
        email: str,
        tenant_id: str,
    ) -> bool:

        user = await Collections.users().find_one(
            {
                "email": email.lower(),
                "tenant_id": tenant_id,
            },
            {
                "_id": 1,
            },
        )

        return user is not None

    @staticmethod
    async def list_by_tenant(
        tenant_id: str,
    ) -> list[dict[str, Any]]:

        cursor = (
            Collections.users()
            .find(
                {
                    "tenant_id": tenant_id,
                }
            )
            .sort("created_at", -1)
        )

        return await cursor.to_list(length=500)

    @staticmethod
    async def update_by_id(
        user_id: str,
        tenant_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any] | None:

        if not ObjectId.is_valid(user_id):
            return None

        updates["updated_at"] = datetime.now(timezone.utc)

        await Collections.users().update_one(
            {
                "_id": ObjectId(user_id),
                "tenant_id": tenant_id,
            },
            {
                "$set": updates,
            },
        )

        return await UserRepository.find_by_id(
            user_id=user_id,
            tenant_id=tenant_id,
        )
