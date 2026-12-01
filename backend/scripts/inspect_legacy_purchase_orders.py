"""Read-only diagnostic. Run from backend with the development .env."""

import asyncio
from app.database.mongodb.connection import MongoDB
from scripts.repair_purchase_order_index import valid_key


def describe(document, field):
    if field not in document:
        return "missing"
    value = document[field]
    if value is None:
        return "null"
    if not isinstance(value, str):
        return f"invalid type: {type(value).__name__}"
    if not value.strip():
        return "blank"
    return "nonempty string"


async def main():
    await MongoDB.connect()
    try:
        db = MongoDB.get_database()
        print(f"Database: {db.name}")
        orders = db["purchase_orders"]
        for name, spec in (await orders.index_information()).items():
            print(
                "Index:",
                name,
                "keys:",
                spec.get("key"),
                "unique:",
                spec.get("unique", False),
                "partial filter:",
                spec.get("partialFilterExpression"),
            )
        valid = {"$and": [valid_key("tenant_id"), valid_key("idempotency_key")]}
        query = {"$expr": {"$not": [valid]}}
        print("Invalid records:", await orders.count_documents(query))
        projection = {
            field: 1
            for field in (
                "_id",
                "purchase_order_id",
                "po_id",
                "tenant_id",
                "idempotency_key",
                "workflow_id",
                "approval_id",
                "status",
                "created_at",
            )
        }
        cursor = orders.find(query, projection).limit(20)
        async for record in cursor:
            print("---")
            for field in (
                "_id",
                "purchase_order_id",
                "po_id",
                "workflow_id",
                "approval_id",
                "status",
                "created_at",
            ):
                if field in record:
                    print(field + ":", record[field])
            for field in ("tenant_id", "idempotency_key"):
                print(field + " state:", describe(record, field))
            if describe(record, "tenant_id") == "nonempty string":
                print("tenant_id (local review only):", record["tenant_id"])
            identifiers = [str(record["_id"])]
            for field in ("purchase_order_id", "po_id"):
                if isinstance(record.get(field), str) and record[field].strip():
                    identifiers.append(record[field])
            # Known workflow references only; zero matches does not prove no history.
            refs = {
                "$or": [
                    {field: {"$in": identifiers}}
                    for field in (
                        "purchase_order_id",
                        "purchase_order.purchase_order_id",
                        "purchase_order.po_id",
                        "purchase_order._id",
                    )
                ]
            }
            print(
                "Known workflow reference matches:",
                await db["workflows"].count_documents(refs),
            )
        print("Read-only inspection complete. No data or indexes changed.")
    finally:
        await MongoDB.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
