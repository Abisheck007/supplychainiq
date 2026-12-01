from datetime import datetime, timezone
from bson import ObjectId
from app.database.mongodb.connection import MongoDB


class FeedbackNotFound(Exception):
    pass


class FeedbackProcessor:
    # Retain the existing physical collection; do not split historical feedback.
    COLLECTION = "evaluation_feedback"

    async def save_feedback(
        self,
        *,
        user_id: str,
        tenant_id: str,
        evaluation_id: str,
        rating: int,
        comment: str | None = None
    ) -> str:
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("Tenant required")
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("User identity required")
        if not ObjectId.is_valid(evaluation_id):
            raise ValueError("Invalid evaluation ID")
        if type(rating) is not int or not 1 <= rating <= 5:
            raise ValueError("Rating must be an integer from 1 to 5")
        database = MongoDB.get_database()
        owned = await database["evaluations"].find_one(
            {"_id": ObjectId(evaluation_id), "tenant_id": tenant_id}, {"_id": 1}
        )
        if owned is None:
            raise FeedbackNotFound()
        document = {
            "user_id": user_id,
            "tenant_id": tenant_id,
            "evaluation_id": evaluation_id,
            "rating": rating,
            "comment": comment,
            "created_at": datetime.now(timezone.utc),
        }
        result = await database[self.COLLECTION].insert_one(document)
        return str(result.inserted_id)


feedback_processor = FeedbackProcessor()
