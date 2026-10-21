from typing import Any, Dict, List, Optional

from app.database.mongodb.connection import MongoDB


class EpisodicMemory:
    """
    Stores previous agent execution episodes.
    """

    COLLECTION_NAME = "episodic_memory"

    async def save(
        self,
        user_id: str,
        trace_id: str,
        task: str,
        result: Dict[str, Any],
    ) -> str:
        """
        Store an agent execution episode.
        """

        db = MongoDB.get_database()

        document = {
            "user_id": user_id,
            "trace_id": trace_id,
            "task": task,
            "result": result,
        }

        inserted = await db[self.COLLECTION_NAME].insert_one(document)

        return str(inserted.inserted_id)

    async def get_recent(
        self,
        user_id: str,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve recent execution episodes.
        """

        db = MongoDB.get_database()

        cursor = (
            db[self.COLLECTION_NAME]
            .find(
                {
                    "user_id": user_id,
                },
                {
                    "_id": 1,
                    "user_id": 1,
                    "trace_id": 1,
                    "task": 1,
                    "result": 1,
                },
            )
            .sort(
                "_id",
                -1,
            )
            .limit(limit)
        )

        episodes = []

        async for document in cursor:

            document["_id"] = str(document["_id"])

            episodes.append(document)

        return episodes


# Global instance
episodic_memory = EpisodicMemory()
