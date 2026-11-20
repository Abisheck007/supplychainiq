from typing import Any

from app.risk.risk_scoring import risk_scoring_engine


class SupplyChainRiskEngine:
    """
    Identifies supply-chain risks from business data.

    This engine is deliberately read-only.
    It does not modify inventory, supplier or procurement records.
    """

    def _create_risk(
        self,
        *,
        category: str,
        title: str,
        description: str,
        probability: int,
        impact: int,
        resource_type: str,
        resource_id: str | None = None,
        evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        score = risk_scoring_engine.calculate(
            probability=probability,
            impact=impact,
        )

        return {
            "category": category,
            "title": title,
            "description": description,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "probability": score["probability"],
            "impact": score["impact"],
            "risk_score": score["risk_score"],
            "severity": score["severity"],
            "evidence": evidence or {},
        }

    def analyze_inventory(
        self,
        inventory_items: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        risks = []

        for item in inventory_items:
            quantity = item.get("quantity")
            reorder_level = item.get("reorder_level")

            if quantity is None or reorder_level is None:
                continue

            try:
                quantity = float(quantity)
                reorder_level = float(reorder_level)
            except (TypeError, ValueError):
                continue

            if quantity < 0 or reorder_level < 0:
                continue

            product_id = str(
                item.get("product_id") or item.get("sku") or item.get("_id", "")
            )

            if quantity == 0:
                risks.append(
                    self._create_risk(
                        category="inventory",
                        title="Inventory Stockout",
                        description=("The product currently has zero available stock."),
                        probability=5,
                        impact=5,
                        resource_type="inventory",
                        resource_id=product_id or None,
                        evidence={
                            "quantity": quantity,
                            "reorder_level": reorder_level,
                        },
                    )
                )

            elif quantity <= reorder_level:
                risks.append(
                    self._create_risk(
                        category="inventory",
                        title="Low Inventory",
                        description=(
                            "Available inventory has reached or fallen "
                            "below its reorder threshold."
                        ),
                        probability=4,
                        impact=3,
                        resource_type="inventory",
                        resource_id=product_id or None,
                        evidence={
                            "quantity": quantity,
                            "reorder_level": reorder_level,
                        },
                    )
                )

        return risks

    def analyze_suppliers(
        self,
        suppliers: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        risks = []

        for supplier in suppliers:
            supplier_id = str(supplier.get("supplier_id") or supplier.get("_id", ""))

            supplier_status = str(supplier.get("status", "active")).strip().lower()

            # ------------------------------------------------
            # 1. Supplier availability
            # ------------------------------------------------

            if supplier_status in {
                "inactive",
                "suspended",
                "blocked",
                "disrupted",
            }:
                risks.append(
                    self._create_risk(
                        category="supplier",
                        title="Supplier Availability Risk",
                        description=(
                            f"Supplier is currently marked as " f"{supplier_status}."
                        ),
                        probability=5,
                        impact=4,
                        resource_type="supplier",
                        resource_id=supplier_id or None,
                        evidence={
                            "supplier_status": supplier_status,
                        },
                    )
                )

            # ------------------------------------------------
            # 2. Supplier rating
            # Assumption: rating scale is 1 to 5
            # ------------------------------------------------

            rating = supplier.get("rating")

            if rating is not None:
                try:
                    rating = float(rating)
                except (TypeError, ValueError):
                    rating = None

            if rating is not None and 1 <= rating <= 5:
                if rating <= 2:
                    risks.append(
                        self._create_risk(
                            category="supplier",
                            title="Poor Supplier Performance",
                            description=(
                                "Supplier rating indicates poor "
                                "historical performance."
                            ),
                            probability=4,
                            impact=4,
                            resource_type="supplier",
                            resource_id=supplier_id or None,
                            evidence={
                                "supplier_rating": rating,
                                "rating_scale": "1-5",
                            },
                        )
                    )

                elif rating <= 3:
                    risks.append(
                        self._create_risk(
                            category="supplier",
                            title="Supplier Performance Concern",
                            description=(
                                "Supplier rating indicates a need "
                                "for closer performance monitoring."
                            ),
                            probability=3,
                            impact=3,
                            resource_type="supplier",
                            resource_id=supplier_id or None,
                            evidence={
                                "supplier_rating": rating,
                                "rating_scale": "1-5",
                            },
                        )
                    )

            # ------------------------------------------------
            # 3. Long supplier lead time
            # Lead time is exposure, NOT proven delivery delay.
            # ------------------------------------------------

            lead_time = supplier.get("lead_time_days")

            if lead_time is not None:
                try:
                    lead_time = float(lead_time)
                except (TypeError, ValueError):
                    lead_time = None

            if lead_time is not None and lead_time >= 0:
                if lead_time >= 30:
                    probability = 4
                    impact = 4

                elif lead_time >= 15:
                    probability = 3
                    impact = 3

                else:
                    probability = None
                    impact = None

                if probability is not None:
                    risks.append(
                        self._create_risk(
                            category="supplier",
                            title="Long Supplier Lead Time",
                            description=(
                                "Supplier lead time is relatively high "
                                "and may increase replenishment exposure."
                            ),
                            probability=probability,
                            impact=impact,
                            resource_type="supplier",
                            resource_id=supplier_id or None,
                            evidence={
                                "lead_time_days": lead_time,
                            },
                        )
                    )

        return risks

    def analyze_procurement(
        self,
        purchase_orders: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        risks = []

        for order in purchase_orders:
            order_status = str(order.get("status", "")).strip().lower()

            order_id = str(
                order.get("purchase_order_id")
                or order.get("order_id")
                or order.get("_id", "")
            )

            if order_status in {
                "delayed",
                "overdue",
                "on_hold",
                "blocked",
            }:
                risks.append(
                    self._create_risk(
                        category="procurement",
                        title="Procurement Delay",
                        description=(
                            "Purchase order requires attention because "
                            "its current status indicates a delay or hold."
                        ),
                        probability=4,
                        impact=4,
                        resource_type="purchase_order",
                        resource_id=order_id or None,
                        evidence={
                            "order_status": order_status,
                        },
                    )
                )

        return risks

    def analyze_shipments(
        self,
        shipments: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:

        risks = []

        for shipment in shipments:
            shipment_status = str(shipment.get("status", "")).strip().lower()

            shipment_id = str(shipment.get("shipment_id") or shipment.get("_id", ""))

            if shipment_status in {
                "delayed",
                "exception",
                "stalled",
                "lost",
            }:
                risks.append(
                    self._create_risk(
                        category="logistics",
                        title="Shipment Disruption",
                        description=(
                            "Shipment status indicates a potential "
                            "logistics disruption."
                        ),
                        probability=4,
                        impact=4,
                        resource_type="shipment",
                        resource_id=shipment_id or None,
                        evidence={
                            "shipment_status": shipment_status,
                        },
                    )
                )

        return risks

    def analyze(
        self,
        *,
        inventory_items: list[dict[str, Any]] | None = None,
        suppliers: list[dict[str, Any]] | None = None,
        purchase_orders: list[dict[str, Any]] | None = None,
        shipments: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:

        risks = []

        risks.extend(self.analyze_inventory(inventory_items or []))

        risks.extend(self.analyze_suppliers(suppliers or []))

        risks.extend(self.analyze_procurement(purchase_orders or []))

        risks.extend(self.analyze_shipments(shipments or []))

        risks.sort(
            key=lambda risk: risk["risk_score"],
            reverse=True,
        )

        return risks


risk_engine = SupplyChainRiskEngine()
