from typing import Any, Dict, List

from bson import ObjectId

from app.database.mongodb.connection import MongoDB
from app.knowledge.ownership import require_identifier


class LongTermMemory:
    """
    Handles persistent long-term memory for SupplyChainIQ users.
    """

    COLLECTION_NAME = "long_term_memory"

    async def save(
        self,
        user_id: str,
        memory: Dict[str, Any],
        *,
        tenant_id: str,
    ) -> str:
        """
        Store a long-term memory for a user.
        """

        tenant_id = require_identifier(tenant_id, "tenant_id")
        user_id = require_identifier(user_id, "user_id")
        db = MongoDB.get_database()

        document = {
            "user_id": user_id,
            "tenant_id": tenant_id,
            "memory": memory,
        }

        result = await db[self.COLLECTION_NAME].insert_one(document)

        return str(result.inserted_id)

    async def get(
        self,
        user_id: str,
        *,
        tenant_id: str,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all long-term memories for a user.
        """

        tenant_id = require_identifier(tenant_id, "tenant_id")
        user_id = require_identifier(user_id, "user_id")
        db = MongoDB.get_database()

        cursor = db[self.COLLECTION_NAME].find(
            {
                "user_id": user_id,
                "tenant_id": tenant_id,
            },
            {
                "_id": 1,
                "user_id": 1,
                "memory": 1,
            },
        )

        memories = []

        async for document in cursor:

            document["_id"] = str(document["_id"])

            memories.append(document)

        return memories


# Global service instance
long_term_memory = LongTermMemory()
