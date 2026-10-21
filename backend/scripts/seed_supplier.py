import asyncio

from app.database.mongodb.connection import (
    connect_to_mongodb,
    close_mongodb_connection,
    get_database,
)

SUPPLIERS = [
    {
        "supplier_id": "SUP001",
        "name": "Global Components Ltd",
        "contact_email": "procurement@globalcomponents.com",
        "contact_phone": "+919876543210",
        "country": "India",
        "rating": 4.5,
        "lead_time_days": 7,
        "status": "active",
    },
    {
        "supplier_id": "SUP002",
        "name": "Prime Industrial Supplies",
        "contact_email": "sales@primeindustrial.com",
        "contact_phone": "+919812345678",
        "country": "India",
        "rating": 4.2,
        "lead_time_days": 10,
        "status": "active",
    },
    {
        "supplier_id": "SUP003",
        "name": "Asia Manufacturing Corp",
        "contact_email": "orders@asiamanufacturing.com",
        "contact_phone": "+919998887777",
        "country": "India",
        "rating": 4.7,
        "lead_time_days": 5,
        "status": "active",
    },
]


async def seed_suppliers():
    print("[Seed] Connecting to MongoDB...")

    await connect_to_mongodb()

    db = get_database()

    collection = db["suppliers"]

    for supplier in SUPPLIERS:

        await collection.update_one(
            {
                "supplier_id": supplier["supplier_id"],
            },
            {
                "$set": supplier,
            },
            upsert=True,
        )

        print(f"[Seed] Upserted {supplier['supplier_id']}")

    print("[Seed] Supplier data inserted successfully")

    await close_mongodb_connection()

    print("[Seed] MongoDB connection closed")


if __name__ == "__main__":
    asyncio.run(seed_suppliers())
