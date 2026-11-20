from datetime import datetime
from typing import Any
from uuid import uuid4

from bson import ObjectId

from app.database.mongodb.connection import MongoDB
from app.risk.risk_assessment import risk_assessment_engine


class RiskService:
    COLLECTION_NAME = "risk_assessments"

    @classmethod
    def _serialize_value(cls, value: Any) -> Any:
        """
        Recursively convert BSON ObjectIds into JSON-safe strings.
        Preserve datetime values for FastAPI's normal JSON encoder.
        """

        if isinstance(value, ObjectId):
            return str(value)

        if isinstance(value, dict):
            return {key: cls._serialize_value(item) for key, item in value.items()}

        if isinstance(value, list):
            return [cls._serialize_value(item) for item in value]

        if isinstance(value, tuple):
            return [cls._serialize_value(item) for item in value]

        return value

    async def create_assessment(
        self,
        tenant_id: str,
    ) -> dict[str, Any]:

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        assessment = await risk_assessment_engine.assess(tenant_id)

        now = datetime.now().astimezone()

        document = {
            "assessment_id": f"RISK-{uuid4().hex[:12].upper()}",
            "tenant_id": tenant_id,
            **assessment,
            "created_at": now,
        }

        collection = MongoDB.get_database()[self.COLLECTION_NAME]

        await collection.insert_one(document)

        # Return a JSON-safe version of the saved document.
        return self._serialize_value(document)

    async def list_assessments(
        self,
        *,
        tenant_id: str,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")

        if skip < 0:
            raise ValueError("skip cannot be negative.")

        collection = MongoDB.get_database()[self.COLLECTION_NAME]

        cursor = (
            collection.find(
                {"tenant_id": tenant_id},
                {"_id": 0},
            )
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )

        documents = await cursor.to_list(length=limit)

        return self._serialize_value(documents)

    async def get_assessment(
        self,
        *,
        tenant_id: str,
        assessment_id: str,
    ) -> dict[str, Any] | None:

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        document = await MongoDB.get_database()[self.COLLECTION_NAME].find_one(
            {
                "tenant_id": tenant_id,
                "assessment_id": assessment_id,
            },
            {"_id": 0},
        )

        if document is None:
            return None

        return self._serialize_value(document)

    async def get_latest_assessment(
        self,
        tenant_id: str,
    ) -> dict[str, Any] | None:

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        document = await MongoDB.get_database()[self.COLLECTION_NAME].find_one(
            {"tenant_id": tenant_id},
            {"_id": 0},
            sort=[("created_at", -1)],
        )

        if document is None:
            return None

        return self._serialize_value(document)


risk_service = RiskService()
