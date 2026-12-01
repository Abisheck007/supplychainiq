"""Offline reconciliation of a missing PO key from its completed execution record.

Dry run by default. Stop all writers and back up the development database
before --apply. Never creates orders, deletes records, or changes indexes.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import math
from collections.abc import Mapping

from bson import ObjectId
from pymongo.errors import PyMongoError

from app.database.mongodb.connection import MongoDB

REFERENCE_PATHS = (
    "response._id",
    "response.purchase_order_id",
    "response.po_id",
    "response.result._id",
    "response.result.purchase_order_id",
    "response.result.po_id",
    "response.purchase_order._id",
    "response.purchase_order.purchase_order_id",
    "metadata.purchase_order_id",
)


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def positive_amount(value):
    return type(value) in (int, float) and value > 0 and math.isfinite(value)


def block(message):
    print(f"BLOCKED: {message}")
    return 2


def validate_response(record, order, oid, tenant_id, purchase_order_id):
    """Accept a complete, identity-matched response; never infer missing fields."""
    response = record.get("response")
    if not isinstance(response, Mapping):
        return "Execution response is missing or is not an object."
    # Direct tool results are the archived executor's contract. Also recognize
    # the two explicit wrapper paths used by the previous inspection script.
    candidates = [response]
    candidates += [
        response[name]
        for name in ("result", "purchase_order")
        if isinstance(response.get(name), Mapping)
    ]
    matches = [
        item
        for item in candidates
        if item.get("purchase_order_id") == purchase_order_id
        or item.get("po_id") == purchase_order_id
        or item.get("_id") in (oid, str(oid))
    ]
    if len(matches) != 1:
        return "No unique purchase-order object in the stored response."
    item = matches[0]
    # Match the business PO ID (either known field) or exact MongoDB _id.
    # Any additional identity field that is present must agree as well.
    for name in ("purchase_order_id", "po_id"):
        if name in item and item[name] != purchase_order_id:
            return f"Response {name} conflicts with the order."
    if "_id" in item and item["_id"] not in (oid, str(oid)):
        return "Response MongoDB _id conflicts with the order."
    for obj in (response, item):
        if "tenant_id" in obj and obj["tenant_id"] != tenant_id:
            return "Response tenant conflicts with the order."
        if (
            "idempotency_key" in obj
            and obj["idempotency_key"] != record["idempotency_key"]
        ):
            return "Response contains a conflicting idempotency key."
        if "success" in obj and obj["success"] is not True:
            return "Stored response does not indicate success."
    for field in ("supplier_id", "product_id", "quantity", "amount"):
        if field not in item or field not in order:
            return f"Purchase details incomplete: {field} is missing. Review history manually."
        a, b = item[field], order[field]
        if field in ("supplier_id", "product_id"):
            valid = nonblank(a) and nonblank(b)
        elif field == "quantity":
            valid = type(a) is int and type(b) is int and a > 0 and b > 0
        else:
            valid = positive_amount(a) and positive_amount(b)
        if not valid or a != b:
            return f"Purchase details invalid or different: {field}."
    if "currency" in item and item["currency"] != order.get("currency"):
        return "Response currency conflicts with the order."
    return None


async def reconcile(db, args):
    if db.name != args.database:
        return block("Connected database does not match --database.")
    oid = ObjectId(args.document_id)
    identity = {
        "_id": oid,
        "tenant_id": args.tenant_id,
        "purchase_order_id": args.purchase_order_id,
    }
    orders, history = db["purchase_orders"], db["idempotency_records"]
    order = await orders.find_one(identity)
    if order is None:
        return block("Exact document, tenant and purchase order not found.")
    if any(order.get(k) != v for k, v in identity.items()):
        return block("Order identity fields do not exactly match.")
    if order.get("status") != "created":
        return block("Unexpected purchase-order status; review manually.")
    if order.get("workflow_id") or order.get("approval_id"):
        return block(
            "Order has an explicit workflow/approval link; review it manually."
        )
    if (
        await orders.count_documents(
            {"tenant_id": args.tenant_id, "purchase_order_id": args.purchase_order_id}
        )
        != 1
    ):
        return block("Purchase-order ID is not unique within the tenant.")
    ids = [oid, str(oid), args.purchase_order_id]
    selector = {"$or": [{path: {"$in": ids}} for path in REFERENCE_PATHS]}
    # Search across tenants so a conflicting historical reference cannot be hidden.
    records = await history.find(selector).limit(2).to_list(length=2)
    print("Database:", db.name)
    print("Order:", args.purchase_order_id)
    print(
        "Matching idempotency records:",
        "2 or more" if len(records) == 2 else len(records),
    )
    if len(records) != 1:
        return block("Exactly one matching history record is required.")
    record = records[0]
    print("History record ID:", record.get("_id"))
    print("Operation:", record.get("operation"))
    print("History status:", record.get("status"))
    print("Tenant matches:", record.get("tenant_id") == args.tenant_id)
    response = record.get("response")
    print(
        "Response field names:",
        sorted(response) if isinstance(response, Mapping) else "not an object",
    )
    if isinstance(response, Mapping):
        for name in ("result", "purchase_order"):
            if isinstance(response.get(name), Mapping):
                print(f"Response {name} field names:", sorted(response[name]))
    if record.get("tenant_id") != args.tenant_id:
        return block("History belongs to a different tenant.")
    if record.get("operation") != "create_purchase_order":
        return block("History operation is not create_purchase_order.")
    if record.get("status") != "completed" or record.get("error") is not None:
        return block("History is not a clean completed execution.")
    key = record.get("idempotency_key")
    if not nonblank(key):
        return block("Original idempotency key is absent or invalid.")
    reason = validate_response(
        record, order, oid, args.tenant_id, args.purchase_order_id
    )
    if reason:
        return block(reason)
    print("PASS: response identity and purchase details match.")
    print("Request hash present:", nonblank(record.get("request_hash")))
    # Never disclose the raw key; preserve it byte-for-byte (no trimming).
    fingerprint = hashlib.sha256(key.encode("utf-8")).hexdigest()
    print("Original key SHA-256:", fingerprint)
    if (
        await history.count_documents(
            {"tenant_id": args.tenant_id, "idempotency_key": key}
        )
        != 1
    ):
        return block("Original key does not uniquely identify one history record.")
    if await orders.count_documents(
        {"tenant_id": args.tenant_id, "idempotency_key": key, "_id": {"$ne": oid}}
    ):
        return block("Original key already belongs to another purchase order.")
    if "idempotency_key" in order:
        if order["idempotency_key"] != key:
            return block("An existing different or null key will not be overwritten.")
        print("PASS: purchase order already has the original key; no changes made.")
        return 0
    if not args.apply:
        print("DRY RUN PASSED: no data or indexes changed.")
        return 0
    if args.expected_key_sha256 != fingerprint:
        return block("Reviewed key fingerprint differs; run the dry run again.")
    # Offline single-document compare-and-set; check reviewed business fields.
    condition = {**identity, "status": "created", "idempotency_key": {"$exists": False}}
    for name in (
        "supplier_id",
        "product_id",
        "quantity",
        "amount",
        "currency",
        "workflow_id",
        "approval_id",
        "created_at",
        "updated_at",
    ):
        condition[name] = order[name] if name in order else {"$exists": False}
    result = await orders.update_one(
        condition, {"$set": {"idempotency_key": key}}, upsert=False
    )
    if not result.acknowledged or result.modified_count != 1:
        return block(
            "Conditional update did not modify exactly one record; re-inspect."
        )
    saved = await orders.find_one(identity, {"idempotency_key": 1})
    if saved is None or saved.get("idempotency_key") != key:
        return block("Post-write verification failed; inspect before retrying.")
    print("PASS: original idempotency key restored and verified.")
    print(
        "One purchase-order document updated. Execution history and indexes unchanged."
    )
    return 0


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--database", required=True)
    p.add_argument("--document-id", required=True)
    p.add_argument("--purchase-order-id", required=True)
    p.add_argument("--tenant-id", required=True)
    p.add_argument("--apply", action="store_true")
    p.add_argument(
        "--expected-key-sha256", help="Fingerprint printed by successful dry run"
    )
    p.add_argument("--confirm-reviewed-link", action="store_true")
    args = p.parse_args()
    if not ObjectId.is_valid(args.document_id):
        p.error("Invalid document ID")
    if not all(
        nonblank(getattr(args, n))
        for n in ("database", "tenant_id", "purchase_order_id")
    ):
        p.error("Database, tenant and purchase-order ID must not be blank")
    if args.apply and (not args.confirm_reviewed_link or not args.expected_key_sha256):
        p.error(
            "--apply requires --confirm-reviewed-link and --expected-key-sha256 from the dry run"
        )
    return args


async def main(args):
    await MongoDB.connect()
    try:
        return await reconcile(MongoDB.get_database(), args)
    except PyMongoError as exc:
        return block(
            f"MongoDB operation failed ({type(exc).__name__}); re-inspect before retrying."
        )
    finally:
        await MongoDB.disconnect()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(parse_args())))
