from typing import Any, Dict, List, Optional

from app.database.mongodb.connection import MongoDB


class SupplierService:
    COLLECTION_NAME = "suppliers"

    async def list_suppliers(
        self,
        tenant_id: str,
        limit: int = 100,
        skip: int = 0,
    ) -> List[Dict[str, Any]]:
        """List suppliers belonging to the authenticated tenant."""

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        db = MongoDB.get_database()

        cursor = (
            db[self.COLLECTION_NAME]
            .find(
                {"tenant_id": tenant_id},
                {"_id": 0},
            )
            .sort("name", 1)
            .skip(skip)
            .limit(limit)
        )

        return await cursor.to_list(length=limit)

    async def get_supplier(
        self,
        supplier_id: str,
        tenant_id: str,
    ) -> Optional[Dict[str, Any]]:
        """Retrieve one supplier within the authenticated tenant."""

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        return await MongoDB.get_database()[self.COLLECTION_NAME].find_one(
            {
                "supplier_id": supplier_id,
                "tenant_id": tenant_id,
            },
            {"_id": 0},
        )


supplier_service = SupplierService()
