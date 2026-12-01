"""Development database index audit; opt in to creation with --apply.
Run from backend: python -m scripts.repair_purchase_order_index
Never deletes, updates, or backfills business documents or drops indexes.
"""

from __future__ import annotations

import argparse
import asyncio
import inspect
import sys

from pymongo import ASCENDING
from pymongo.errors import PyMongoError

from app.database.mongodb.connection import MongoDB
from app.reliability.unique_index import require_tenant_idempotency_index

KEYS = [("tenant_id", ASCENDING), ("idempotency_key", ASCENDING)]
INDEX_NAME = "uq_purchase_orders_tenant_idempotency"


def valid_key(field: str) -> dict:
    value = "$" + field
    return {
        "$cond": [
            {"$eq": [{"$type": value}, "string"]},
            {"$ne": [{"$trim": {"input": value}}, ""]},
            False,
        ]
    }


async def main(apply: bool) -> int:
    await MongoDB.connect()
    try:
        db = MongoDB.get_database()
        print(f"Database: {db.name}")
        collection = db["purchase_orders"]
        indexes = await collection.index_information()
        print("Existing purchase-order indexes:")
        for name, spec in indexes.items():
            print(
                name,
                "keys=",
                spec.get("key"),
                "unique=",
                spec.get("unique", False),
                "sparse=",
                spec.get("sparse", False),
                "partial=",
                "partialFilterExpression" in spec,
            )
        try:
            await require_tenant_idempotency_index(collection)
        except RuntimeError:
            pass
        else:
            print("PASS: required full compound unique index already exists.")
            return 0

        valid = {"$and": [valid_key("tenant_id"), valid_key("idempotency_key")]}
        invalid = await collection.count_documents({"$expr": {"$not": [valid]}})
        cursor = collection.aggregate(
            [
                {"$match": {"$expr": valid}},
                {
                    "$group": {
                        "_id": {"tenant": "$tenant_id", "key": "$idempotency_key"},
                        "count": {"$sum": 1},
                    }
                },
                {"$match": {"count": {"$gt": 1}}},
                {"$count": "groups"},
            ],
            allowDiskUse=True,
        )
        if inspect.isawaitable(cursor):
            cursor = await cursor
        duplicates = await cursor.to_list(length=1)
        duplicate_groups = duplicates[0]["groups"] if duplicates else 0
        print(f"Documents with invalid/missing tenant or idempotency key: {invalid}")
        print(f"Duplicate valid key groups: {duplicate_groups}")
        if invalid or duplicate_groups:
            print("BLOCKED: review legacy records; no changes made.")
            return 2
        if not apply:
            print(
                "Preflight passed; no changes made. Use --apply only on the backed-up development database with writers stopped."
            )
            return 0
        if INDEX_NAME in indexes:
            print(
                "BLOCKED: proposed index name already exists with another definition. No index dropped."
            )
            return 2
        await collection.create_index(KEYS, name=INDEX_NAME, unique=True)
        await require_tenant_idempotency_index(collection)
        print("PASS: required full compound unique index verified.")
        return 0
    except (PyMongoError, RuntimeError) as exc:
        print(
            f"BLOCKED: {type(exc).__name__}; inspect local database logs before retrying.",
            file=sys.stderr,
        )
        return 2
    finally:
        await MongoDB.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create the index after successful preflight",
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.apply)))
