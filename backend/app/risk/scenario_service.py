from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.database.mongodb.connection import MongoDB
from app.risk.risk_scoring import risk_scoring_engine
from app.risk.mitigation_service import mitigation_service


class ScenarioService:
    COLLECTION_NAME = "risk_scenarios"

    async def create_scenario(
        self,
        *,
        tenant_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        probability = payload["probability"]
        impact = payload["impact"]

        # Calculate risk score
        scoring = risk_scoring_engine.calculate(
            probability=probability,
            impact=impact,
        )

        # Prepare risk details for mitigation recommendations
        risk = {
            "category": payload["category"],
            "title": payload["name"],
            "description": payload["description"],
            "resource_type": payload["resource_type"],
            "resource_id": payload.get("resource_id"),
            **scoring,
        }

        recommendations = mitigation_service.generate(risk)

        now = datetime.now(timezone.utc)

        # Prepare scenario document
        document = {
            "scenario_id": f"SCN-{uuid4().hex[:12].upper()}",
            "tenant_id": tenant_id,
            "name": payload["name"],
            "description": payload["description"],
            "category": payload["category"],
            "resource_type": payload["resource_type"],
            "resource_id": payload.get("resource_id"),
            "probability": scoring["probability"],
            "impact": scoring["impact"],
            "risk_score": scoring["risk_score"],
            "severity": scoring["severity"],
            "assumptions": payload.get("assumptions", {}),
            "recommendations": recommendations,
            "simulation_type": "hypothetical",
            "created_at": now,
        }

        collection = MongoDB.get_database()[self.COLLECTION_NAME]

        # Insert into MongoDB
        await collection.insert_one(document)

        # Exclude MongoDB ObjectId from the API response
        response_document = {
            key: value for key, value in document.items() if key != "_id"
        }

        return response_document

    async def list_scenarios(
        self,
        *,
        tenant_id: str,
        limit: int = 100,
        skip: int = 0,
    ) -> list[dict[str, Any]]:

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        if not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500.")

        if skip < 0:
            raise ValueError("skip cannot be negative.")

        collection = MongoDB.get_database()[self.COLLECTION_NAME]

        cursor = (
            collection.find(
                {"tenant_id": tenant_id},
                {"_id": 0},
            )
            .sort("created_at", -1)
            .skip(skip)
            .limit(limit)
        )

        return await cursor.to_list(length=limit)

    async def get_scenario(
        self,
        *,
        tenant_id: str,
        scenario_id: str,
    ) -> dict[str, Any] | None:

        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        return await MongoDB.get_database()[self.COLLECTION_NAME].find_one(
            {
                "tenant_id": tenant_id,
                "scenario_id": scenario_id,
            },
            {"_id": 0},
        )


scenario_service = ScenarioService()
