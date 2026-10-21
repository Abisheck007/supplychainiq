from datetime import datetime, timezone
from typing import Any, Dict

from app.database.mongodb.connection import MongoDB


class FeedbackProcessor:

    COLLECTION = "evaluation_feedback"

    async def save_feedback(
        self,
        *,
        user_id: str,
        evaluation_id: str,
        rating: int,
        comment: str | None = None,
    ) -> str:

        database = MongoDB.get_database()

        document = {
            "user_id": user_id,
            "evaluation_id": evaluation_id,
            "rating": rating,
            "comment": comment,
            "created_at": datetime.now(timezone.utc),
        }

        result = await database[self.COLLECTION].insert_one(document)

        return str(result.inserted_id)


feedback_processor = FeedbackProcessor()
