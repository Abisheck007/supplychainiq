from datetime import datetime
from typing import Any

from app.database.mongodb.connection import MongoDB


class DashboardService:
    """Build dashboard metrics from existing SupplyChainIQ collections."""

    @staticmethod
    async def get_summary(tenant_id: str) -> dict[str, Any]:
        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        db = MongoDB.get_database()

        # Keep dashboard results scoped to the authenticated tenant.
        tenant_filter = {"tenant_id": tenant_id}

        inventory_collection = db["inventory"]
        suppliers_collection = db["suppliers"]
        purchase_orders_collection = db["purchase_orders"]

        # Summary counts
        total_products = await inventory_collection.count_documents(tenant_filter)
        total_suppliers = await suppliers_collection.count_documents(tenant_filter)
        total_purchase_orders = await purchase_orders_collection.count_documents(
            tenant_filter
        )

        # Aggregate purchase-order amount without loading every order.
        spending_pipeline = [
            {"$match": tenant_filter},
            {
                "$group": {
                    "_id": None,
                    "total_amount": {"$sum": "$amount"},
                }
            },
        ]

        spending_cursor = await purchase_orders_collection.aggregate(spending_pipeline)
        spending_result = await spending_cursor.to_list(length=1)

        total_spend = (
            float(spending_result[0].get("total_amount", 0)) if spending_result else 0.0
        )

        # Inventory grouped by its stored status.
        inventory_pipeline = [
            {"$match": tenant_filter},
            {
                "$group": {
                    "_id": {"$ifNull": ["$status", "unknown"]},
                    "count": {"$sum": 1},
                    "quantity": {
                        "$sum": {
                            "$ifNull": [
                                "$quantity",
                                {"$ifNull": ["$available_quantity", 0]},
                            ]
                        }
                    },
                }
            },
            {"$sort": {"_id": 1}},
        ]

        inventory_cursor = await inventory_collection.aggregate(inventory_pipeline)
        inventory_result = await inventory_cursor.to_list(length=100)

        inventory_by_status = [
            {
                "status": item["_id"],
                "product_count": item["count"],
                "total_quantity": item["quantity"],
            }
            for item in inventory_result
        ]

        # Recent orders
        cursor = (
            purchase_orders_collection.find(
                tenant_filter,
                {
                    "_id": 0,
                    "purchase_order_id": 1,
                    "supplier_id": 1,
                    "product_id": 1,
                    "quantity": 1,
                    "amount": 1,
                    "currency": 1,
                    "status": 1,
                    "created_at": 1,
                },
            )
            .sort("created_at", -1)
            .limit(5)
        )

        recent_orders = await cursor.to_list(length=5)

        # Convert datetime values into JSON-friendly strings.
        for order in recent_orders:
            created_at = order.get("created_at")
            if isinstance(created_at, datetime):
                order["created_at"] = created_at.isoformat()

            if order.get("amount") is not None:
                order["amount"] = float(order["amount"])

        return {
            "tenant_id": tenant_id,
            "generated_at": datetime.now().astimezone().isoformat(),
            "summary": {
                "total_products": total_products,
                "total_suppliers": total_suppliers,
                "total_purchase_orders": total_purchase_orders,
                "total_purchase_order_spend": total_spend,
                "currency": "INR",
            },
            "inventory_by_status": inventory_by_status,
            "recent_purchase_orders": recent_orders,
        }
