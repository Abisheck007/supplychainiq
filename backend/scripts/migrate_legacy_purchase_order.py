"""Review and optionally backfill ONE verified independent legacy order.

Run offline against a backed-up development database. No orders or indexes
are created/deleted. A dry run cannot prove historical independence.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone

from bson import ObjectId
from pymongo.errors import PyMongoError

from app.database.mongodb.connection import MongoDB


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--document-id", required=True)
    parser.add_argument("--purchase-order-id", required=True)
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-independent-legacy", action="store_true")
    args = parser.parse_args()
    for field in ("database", "document_id", "purchase_order_id", "tenant_id"):
        if not getattr(args, field).strip():
            parser.error(f"{field} must not be blank")
    if not ObjectId.is_valid(args.document_id):
        parser.error("Invalid MongoDB document ID")
    if args.apply and not args.confirm_independent_legacy:
        parser.error("--apply requires --confirm-independent-legacy")
    return args


async def migrate(db, args) -> int:
    if db.name != args.database:
        print("BLOCKED: connected database does not match --database.")
        return 2

    oid = ObjectId(args.document_id)
    key = f"legacy:purchase_order:{oid}"
    identity = {
        "_id": oid,
        "tenant_id": args.tenant_id,
        "purchase_order_id": args.purchase_order_id,
    }
    orders = db["purchase_orders"]
    order = await orders.find_one(
        identity,
        {
            "tenant_id": 1,
            "purchase_order_id": 1,
            "idempotency_key": 1,
            "workflow_id": 1,
            "approval_id": 1,
            "status": 1,
            "created_at": 1,
        },
    )
    if order is None:
        print("BLOCKED: exact document/tenant/order identity not found.")
        return 2
    if order.get("status") != "created":
        print("BLOCKED: unexpected purchase-order status; review manually.")
        return 2
    if "idempotency_key" in order and order["idempotency_key"] != key:
        print("BLOCKED: an existing key or null field will not be overwritten.")
        return 2
    if order.get("workflow_id") or order.get("approval_id"):
        print("BLOCKED: order has a workflow or approval link.")
        return 2

    existing_collections = set(await db.list_collection_names())
    required = {"workflows", "approval_requests", "idempotency_records", "audit_logs"}
    if not required.issubset(existing_collections):
        print(
            "BLOCKED: expected history collections missing:",
            sorted(required - existing_collections),
        )
        return 2

    # Search known reference paths, not just the earlier workflow paths.
    # Search across tenants to detect inconsistent historical links as well.
    ids = [oid, str(oid), args.purchase_order_id]
    ref_paths = (
        "purchase_order_id",
        "po_id",
        "purchase_order._id",
        "purchase_order.purchase_order_id",
        "purchase_order.po_id",
    )
    paths_by_collection = {
        "workflows": ref_paths
        + (
            "result.purchase_order_id",
            "result.purchase_order.purchase_order_id",
        ),
        "approval_requests": (
            "resource_id",
            "payload.purchase_order_id",
            "payload.purchase_order.purchase_order_id",
            "payload.purchase_order._id",
            "payload.po_id",
        ),
        "idempotency_records": (
            "response._id",
            "response.purchase_order_id",
            "response.po_id",
            "response.result._id",
            "response.result.purchase_order_id",
            "response.result.po_id",
            "response.purchase_order._id",
            "response.purchase_order.purchase_order_id",
            "metadata.purchase_order_id",
        ),
        "audit_logs": (
            "resource_id",
            "metadata.purchase_order_id",
            "metadata.purchase_order.purchase_order_id",
        ),
    }
    hits = {}
    print("Database:", db.name)
    print("Order:", args.purchase_order_id)
    print("Candidate legacy key:", key)
    for collection, paths in paths_by_collection.items():
        hits[collection] = await db[collection].count_documents(
            {"$or": [{path: {"$in": ids}} for path in paths]}
        )
        print(f"Known reference matches in {collection}: {hits[collection]}")

    if any(
        hits[name] for name in ("workflows", "approval_requests", "idempotency_records")
    ):
        print("BLOCKED: linked history requires manual key reconciliation.")
        return 2

    collision = {"tenant_id": args.tenant_id, "idempotency_key": key}
    if await orders.count_documents({**collision, "_id": {"$ne": oid}}):
        print("BLOCKED: candidate key is assigned to another order.")
        return 2
    if await db["idempotency_records"].count_documents(collision):
        print("BLOCKED: candidate key is already present in execution history.")
        return 2

    if order.get("idempotency_key") == key:
        print("PASS: exact record already has the legacy key; no write.")
        return 0

    print("Review audit events and earlier request/seed/import history locally.")
    print("Zero known reference matches do not prove independent origin.")
    if not args.apply:
        print("DRY RUN: no data or indexes changed.")
        return 0

    # Compare-and-set: only the reviewed exact record with an absent key.
    # Preserve status, tenant, price, quantity and original timestamps.
    result = await orders.update_one(
        {
            **identity,
            "status": "created",
            "idempotency_key": {"$exists": False},
            "workflow_id": order.get("workflow_id"),
            "approval_id": order.get("approval_id"),
        },
        {"$set": {"idempotency_key": key}},
    )
    if result.modified_count != 1:
        print("BLOCKED: record changed or write was not applied; re-inspect.")
        return 2
    stored = await orders.find_one({**identity, "idempotency_key": key}, {"_id": 1})
    if stored is None:
        print("BLOCKED: post-write verification failed; inspect before retrying.")
        return 2
    print("PASS: one legacy key backfilled and verified.")
    print("Migration UTC:", datetime.now(timezone.utc).isoformat())
    print("Save this output with the migration change record.")
    return 0


async def main(args) -> int:
    await MongoDB.connect()
    try:
        return await migrate(MongoDB.get_database(), args)
    except PyMongoError as exc:
        print(f"BLOCKED: MongoDB operation failed ({type(exc).__name__}).")
        print("Re-run the read-only diagnostic before attempting another write.")
        return 2
    finally:
        await MongoDB.disconnect()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(parse_args())))
