from datetime import datetime, timezone
from uuid import uuid4
from typing import Any
import math
from pymongo.errors import DuplicateKeyError
from app.database.mongodb.connection import MongoDB
from app.reliability.unique_index import require_tenant_idempotency_index


class PurchaseOrderError(Exception):
    """Base error for purchase-order operations."""


class PurchaseOrderReferenceError(PurchaseOrderError):
    """Raised when a supplier or product cannot be found."""


class PurchaseOrderService:
    @staticmethod
    async def create_purchase_order(
        *,
        tenant_id: str,
        supplier_id: str,
        product_id: str,
        quantity: int,
        amount: float,
        idempotency_key: str,
    ) -> dict[str, Any]:
        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        if not idempotency_key:
            raise ValueError("Idempotency key is required.")

        if not supplier_id or not product_id:
            raise ValueError("supplier_id and product_id are required.")

        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise ValueError("quantity must be a positive integer.")

        if (
            isinstance(amount, bool)
            or not isinstance(amount, (int, float))
            or not math.isfinite(amount)
            or amount <= 0
        ):
            raise ValueError("amount must be a finite positive number.")

        db = MongoDB.get_database()
        await require_tenant_idempotency_index(db["purchase_orders"])

        # These lookups assume supplier and inventory records are
        # tenant-scoped and contain tenant_id.
        supplier = await db["suppliers"].find_one(
            {"supplier_id": supplier_id, "tenant_id": tenant_id}
        )
        if supplier is None:
            raise PurchaseOrderReferenceError(
                "Supplier not found for the authenticated tenant."
            )

        product = await db["inventory"].find_one(
            {"product_id": product_id, "tenant_id": tenant_id}
        )
        if product is None:
            raise PurchaseOrderReferenceError(
                "Product not found for the authenticated tenant."
            )

        now = datetime.now(timezone.utc)
        order = {
            "purchase_order_id": f"PO-{uuid4().hex[:12].upper()}",
            "tenant_id": tenant_id,
            "supplier_id": supplier_id,
            "product_id": product_id,
            "quantity": quantity,
            "amount": float(amount),
            "idempotency_key": idempotency_key,
            "currency": "INR",
            "status": "created",
            "created_at": now,
            "updated_at": now,
        }

        try:
            result = await db["purchase_orders"].insert_one(order)
            order["_id"] = str(result.inserted_id)
            return order

        except DuplicateKeyError:
            # A previous attempt may have inserted the order before
            # its caller timed out. Look up the existing order by key.
            existing = await db["purchase_orders"].find_one(
                {
                    "tenant_id": tenant_id,
                    "idempotency_key": idempotency_key,
                }
            )

            # If another unique constraint caused the collision,
            # do not disguise it as an idempotent replay.
            if existing is None:
                raise

            same_request = (
                existing.get("supplier_id") == supplier_id
                and existing.get("product_id") == product_id
                and existing.get("quantity") == quantity
                and existing.get("amount") == float(amount)
            )

            if not same_request:
                raise ValueError(
                    "Idempotency key was already used for a different purchase order."
                )

            existing["_id"] = str(existing["_id"])
            return existing

    @staticmethod
    async def list_purchase_orders(
        *,
        tenant_id: str,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:
        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        db = MongoDB.get_database()

        cursor = (
            db["purchase_orders"]
            .find({"tenant_id": tenant_id}, {"_id": 0, "idempotency_key": 0})
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )

        return await cursor.to_list(length=limit)

    @staticmethod
    async def get_purchase_order(
        *,
        tenant_id: str,
        purchase_order_id: str,
    ) -> dict[str, Any] | None:
        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        db = MongoDB.get_database()

        return await db["purchase_orders"].find_one(
            {
                "tenant_id": tenant_id,
                "purchase_order_id": purchase_order_id,
            },
            {"_id": 0, "idempotency_key": 0},
        )
