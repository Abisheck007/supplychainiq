from pymongo.asynchronous.database import AsyncDatabase

from app.database.mongodb.connection import MongoDB
from app.api.middleware.auth_middleware import get_current_user


def get_database() -> AsyncDatabase:
    """
    FastAPI dependency that returns the active MongoDB database.
    """
    return MongoDB.get_database()
