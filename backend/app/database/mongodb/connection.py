from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.config import settings


class MongoDB:
    """
    MongoDB connection manager for SupplyChainIQ.
    """

    client: AsyncMongoClient | None = None
    database: AsyncDatabase | None = None

    @classmethod
    async def connect(cls) -> None:
        """
        Establish MongoDB connection.
        """

        if cls.client is not None:
            return

        cls.client = AsyncMongoClient(
            settings.mongo_uri,
            serverSelectionTimeoutMS=5000,
        )

        # Verify connection.
        await cls.client.admin.command("ping")

        cls.database = cls.client[settings.mongo_db_name]

        print(
            f"[MongoDB] Connected successfully "
            f"to database: {settings.mongo_db_name}"
        )

    @classmethod
    async def disconnect(cls) -> None:
        """
        Close MongoDB connection.
        """

        if cls.client is not None:
            await cls.client.close()

            cls.client = None
            cls.database = None

            print("[MongoDB] Connection closed")

    @classmethod
    def get_database(cls) -> AsyncDatabase:
        """
        Return active MongoDB database.
        """

        if cls.database is None:
            raise RuntimeError(
                "MongoDB is not initialized. " "Call MongoDB.connect() first."
            )

        return cls.database
