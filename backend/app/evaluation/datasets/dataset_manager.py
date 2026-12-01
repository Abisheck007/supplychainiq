from datetime import datetime, timezone
from typing import Any, Dict, List

from app.database.mongodb.connection import MongoDB


class EvaluationDatasetManager:

    COLLECTION = "evaluation_datasets"

    async def create_dataset(
        self,
        *,
        name: str,
        description: str,
        samples: List[Dict[str, Any]],
        user_id: str,
        tenant_id: str,
    ) -> str:

        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("Tenant required")
        database = MongoDB.get_database()

        document = {
            "name": name,
            "description": description,
            "samples": samples,
            "user_id": user_id,
            "tenant_id": tenant_id,
            "created_at": datetime.now(timezone.utc),
        }

        result = await database[self.COLLECTION].insert_one(document)

        return str(result.inserted_id)

    async def get_dataset(
        self,
        *,
        dataset_id: str,
        tenant_id: str,
    ) -> Dict[str, Any] | None:

        from bson import ObjectId

        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("Tenant required")
        database = MongoDB.get_database()

        if not ObjectId.is_valid(dataset_id):
            return None
        document = await database[self.COLLECTION].find_one(
            {"_id": ObjectId(dataset_id), "tenant_id": tenant_id}
        )

        if not document:
            return None

        document["_id"] = str(document["_id"])

        return document


dataset_manager = EvaluationDatasetManager()
