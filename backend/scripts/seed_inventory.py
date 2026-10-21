import asyncio

from app.database.mongodb.connection import MongoDB

INVENTORY_DATA = [
    {
        "product_id": "P1001",
        "quantity": 250,
        "warehouse": "WH-001",
        "status": "available",
    },
    {
        "product_id": "P1002",
        "quantity": 120,
        "warehouse": "WH-002",
        "status": "available",
    },
    {
        "product_id": "P1003",
        "quantity": 75,
        "warehouse": "WH-001",
        "status": "available",
    },
]


async def seed_inventory():
    print("[Seed] Connecting to MongoDB...")

    await MongoDB.connect()

    db = MongoDB.get_database()

    collection = db["inventory"]

    for item in INVENTORY_DATA:

        await collection.update_one(
            {"product_id": item["product_id"]},
            {"$set": item},
            upsert=True,
        )

        print(f"[Seed] Upserted {item['product_id']}")

    print("[Seed] Inventory data inserted successfully")

    await MongoDB.disconnect()

    print("[Seed] MongoDB connection closed")


if __name__ == "__main__":
    asyncio.run(seed_inventory())
