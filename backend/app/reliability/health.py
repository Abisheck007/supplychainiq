"""
Health and dependency checks for SupplyChainIQ.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.database.mongodb.connection import MongoDB


class HealthService:
    """
    Provides liveness, readiness and dependency health checks.
    """

    @staticmethod
    async def check_mongodb() -> dict[str, Any]:

        try:

            database = MongoDB.get_database()

            await database.command("ping")

            return {
                "status": "healthy",
                "dependency": "mongodb",
            }

        except Exception as exc:

            return {
                "status": "unhealthy",
                "dependency": "mongodb",
                "error": str(exc),
            }

    @classmethod
    async def readiness(cls) -> dict[str, Any]:

        mongodb = await cls.check_mongodb()

        dependencies = {
            "mongodb": mongodb,
        }

        ready = all(item["status"] == "healthy" for item in dependencies.values())

        return {
            "status": ("ready" if ready else "not_ready"),
            "timestamp": datetime.now(timezone.utc),
            "dependencies": dependencies,
        }

    @staticmethod
    def liveness() -> dict[str, Any]:

        return {
            "status": "alive",
            "timestamp": datetime.now(timezone.utc),
        }


health_service = HealthService()
