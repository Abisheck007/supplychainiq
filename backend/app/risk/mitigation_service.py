from typing import Any


class MitigationService:
    """
    Generates actionable recommendations for identified risks.
    Recommendations are advisory and do not modify business records.
    """

    RECOMMENDATIONS = {
        "inventory": {
            "low": [
                "Monitor the product's stock level.",
                "Review the next replenishment cycle.",
            ],
            "medium": [
                "Review the reorder quantity.",
                "Check supplier replenishment lead time.",
            ],
            "high": [
                "Prioritize replenishment for this product.",
                "Review alternative suppliers.",
                "Check whether open purchase orders can cover demand.",
            ],
            "critical": [
                "Treat the stockout as an immediate operational priority.",
                "Check alternative warehouses for available stock.",
                "Evaluate expedited replenishment options.",
            ],
        },
        "supplier": {
            "low": [
                "Continue monitoring supplier performance.",
            ],
            "medium": [
                "Review supplier delivery performance.",
                "Check whether alternative suppliers are available.",
            ],
            "high": [
                "Review open orders associated with this supplier.",
                "Evaluate alternative sourcing options.",
                "Contact the supplier to confirm availability.",
            ],
            "critical": [
                "Escalate the supplier availability issue.",
                "Identify alternative suppliers.",
                "Review the impact on dependent purchase orders.",
            ],
        },
        "procurement": {
            "low": [
                "Monitor the purchase order status.",
            ],
            "medium": [
                "Confirm the expected delivery schedule.",
                "Review the order with the procurement team.",
            ],
            "high": [
                "Contact the supplier for an updated delivery commitment.",
                "Assess the effect on dependent inventory requirements.",
            ],
            "critical": [
                "Escalate the affected purchase order.",
                "Evaluate alternative sourcing or fulfillment.",
                "Prepare a contingency plan for affected operations.",
            ],
        },
        "logistics": {
            "low": [
                "Continue monitoring shipment progress.",
            ],
            "medium": [
                "Confirm the shipment's expected arrival.",
                "Review alternative transport options.",
            ],
            "high": [
                "Contact the logistics provider.",
                "Evaluate alternate routes or carriers.",
            ],
            "critical": [
                "Escalate the shipment disruption.",
                "Assess downstream inventory and customer impact.",
                "Prepare an alternate fulfillment plan.",
            ],
        },
        "operational": {
            "low": [
                "Continue monitoring the operational indicator.",
            ],
            "medium": [
                "Review the operational process and its dependencies.",
            ],
            "high": [
                "Create a mitigation plan and assign an owner.",
            ],
            "critical": [
                "Escalate the operational risk for immediate review.",
                "Prepare a business continuity response.",
            ],
        },
    }

    @classmethod
    def generate(
        cls,
        risk: dict[str, Any],
    ) -> list[str]:
        category = str(risk.get("category", "operational")).lower()
        severity = str(risk.get("severity", "medium")).lower()

        category_rules = cls.RECOMMENDATIONS.get(
            category,
            cls.RECOMMENDATIONS["operational"],
        )

        return list(
            category_rules.get(
                severity,
                category_rules["medium"],
            )
        )

    @classmethod
    def enrich_risks(
        cls,
        risks: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        enriched = []

        for risk in risks:
            item = dict(risk)
            item["recommendations"] = cls.generate(item)
            enriched.append(item)

        return enriched


mitigation_service = MitigationService()
