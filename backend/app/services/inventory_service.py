from typing import Any, Dict, Optional

from app.database.mongodb.connection import MongoDB


class InventoryService:
    COLLECTION_NAME = "inventory"

    async def get_inventory(
        self,
        product_id: str,
        tenant_id: str,
    ) -> Optional[Dict[str, Any]]:
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("Authenticated tenant context is required.")

        db = MongoDB.get_database()
        collection = db[self.COLLECTION_NAME]

        query: Dict[str, Any] = {"product_id": product_id, "tenant_id": tenant_id}

        document = await collection.find_one(query, {"_id": 0})

        if document is None:
            return None

        # Normalize the field names used by the frontend.
        document["quantity"] = document.get(
            "quantity",
            document.get("available_quantity", 0),
        )
        document["warehouse"] = document.get(
            "warehouse",
            document.get("warehouse_id"),
        )

        return document
