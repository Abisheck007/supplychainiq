from typing import Any, Dict, Optional

from app.database.mongodb.connection import MongoDB


class InventoryService:
    """
    Service responsible for retrieving inventory
    information from MongoDB.
    """

    COLLECTION_NAME = "inventory"

    async def get_inventory(
        self,
        product_id: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve inventory for a product from MongoDB.
        """

        db = MongoDB.get_database()

        collection = db[self.COLLECTION_NAME]

        document = await collection.find_one({"product_id": product_id})

        if document is None:
            return None

        if "_id" in document:
            document["_id"] = str(document["_id"])

        return document
