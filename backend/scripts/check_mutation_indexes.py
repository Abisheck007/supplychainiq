"""Run from backend with `python -m scripts.check_mutation_indexes`. Read only."""

import asyncio
from app.database.mongodb.connection import MongoDB
from app.reliability.unique_index import require_tenant_idempotency_index


async def main() -> int:
    await MongoDB.connect()
    try:
        db = MongoDB.get_database()
        failed = False
        for name in ("purchase_orders", "idempotency_records"):
            try:
                await require_tenant_idempotency_index(db[name])
            except RuntimeError:
                print(f"{name}: MISSING required full compound unique index")
                failed = True
            else:
                print(f"{name}: PASS")
        return int(failed)
    finally:
        await MongoDB.disconnect()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
