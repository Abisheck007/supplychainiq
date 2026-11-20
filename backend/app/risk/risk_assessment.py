from typing import Any

from app.database.mongodb.connection import MongoDB
from app.risk.risk_engine import risk_engine
from app.risk.mitigation_service import mitigation_service


class RiskAssessmentError(Exception):
    """Raised when a risk assessment cannot be completed."""


class RiskAssessmentEngine:
    """
    Collects tenant-scoped supply-chain data and evaluates risks.

    Current supported sources:
    - inventory
    - suppliers
    - purchase_orders

    Shipment analysis will be enabled after a real shipment data source
    is integrated.
    """

    async def _load_inventory(
        self,
        tenant_id: str,
    ) -> list[dict[str, Any]]:
        db = MongoDB.get_database()

        cursor = db["inventory"].find(
            {"tenant_id": tenant_id},
            {"_id": 0},
        )

        documents = await cursor.to_list(length=5000)

        normalized = []

        for document in documents:
            item = dict(document)

            item["quantity"] = item.get(
                "quantity",
                item.get("available_quantity"),
            )

            # Do not invent a reorder level if it is absent.
            item["reorder_level"] = item.get("reorder_level")

            normalized.append(item)

        return normalized

    async def _load_suppliers(
        self,
        tenant_id: str,
    ) -> list[dict[str, Any]]:
        db = MongoDB.get_database()

        cursor = (
            db["suppliers"]
            .find(
                {"tenant_id": tenant_id},
                {"_id": 0},
            )
            .sort("name", 1)
        )

        return await cursor.to_list(length=5000)

    async def _load_purchase_orders(
        self,
        tenant_id: str,
    ) -> list[dict[str, Any]]:
        db = MongoDB.get_database()

        cursor = (
            db["purchase_orders"]
            .find(
                {"tenant_id": tenant_id},
                {"_id": 0, "idempotency_key": 0},
            )
            .sort("created_at", -1)
        )

        return await cursor.to_list(length=5000)

    async def assess(
        self,
        tenant_id: str,
    ) -> dict[str, Any]:
        if not tenant_id:
            raise ValueError("Authenticated tenant_id is required.")

        try:
            inventory_items = await self._load_inventory(tenant_id)
            suppliers = await self._load_suppliers(tenant_id)
            purchase_orders = await self._load_purchase_orders(tenant_id)

            risks = risk_engine.analyze(
                inventory_items=inventory_items,
                suppliers=suppliers,
                purchase_orders=purchase_orders,
                shipments=[],
            )

            risks = mitigation_service.enrich_risks(risks)

            severity_summary = {
                "low": 0,
                "medium": 0,
                "high": 0,
                "critical": 0,
            }

            category_summary: dict[str, int] = {}

            for risk in risks:
                severity = risk["severity"]
                category = risk["category"]

                severity_summary[severity] += 1
                category_summary[category] = category_summary.get(category, 0) + 1

            return {
                "total_risks": len(risks),
                "severity_summary": severity_summary,
                "category_summary": category_summary,
                "risks": risks,
                "source_summary": {
                    "inventory_records": len(inventory_items),
                    "supplier_records": len(suppliers),
                    "purchase_orders": len(purchase_orders),
                    "shipment_records": 0,
                },
            }

        except Exception as exc:
            raise RiskAssessmentError(
                "Unable to complete the supply-chain risk assessment."
            ) from exc


risk_assessment_engine = RiskAssessmentEngine()
