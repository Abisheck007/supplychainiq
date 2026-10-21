from typing import Any, Dict, Optional

from app.database.mongodb.connection import MongoDB


class SupplierService:
    COLLECTION_NAME = "suppliers"

    async def get_supplier(
        self,
        supplier_id: str,
        tenant_id: str,
    ) -> Optional[Dict[str, Any]]:
        db = MongoDB.get_database()

        return await db[self.COLLECTION_NAME].find_one(
            {
                "supplier_id": supplier_id,
                "tenant_id": tenant_id,
            },
            {"_id": 0},
        )
