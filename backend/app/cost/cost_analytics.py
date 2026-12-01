"""Tenant-scoped cost analytics for SupplyChainIQ (Phase 3).

Reads Phase 2 normalized cost records and recognizable legacy records.
Workflow cost records are rollups, not extra direct spending.
All time windows use UTC and include today.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from app.cost.money import nonnegative_decimal, usd


@dataclass(frozen=True)
class CostWindow:
    days: int
    start: datetime
    end_exclusive: datetime

    def to_dict(self) -> dict[str, Any]:
        return {
            "days": self.days,
            "start": self.start.isoformat(),
            "end_exclusive": self.end_exclusive.isoformat(),
        }


def make_cost_window(
    days: int = 30,
    now: datetime | None = None,
) -> CostWindow:
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 365:
        raise ValueError("days must be between 1 and 365")

    today = now or datetime.now(timezone.utc)

    if today.tzinfo is None:
        raise ValueError("now must be timezone-aware")

    today = today.astimezone(timezone.utc)

    tomorrow = datetime(
        today.year,
        today.month,
        today.day,
        tzinfo=timezone.utc,
    ) + timedelta(days=1)

    return CostWindow(
        days=days,
        start=tomorrow - timedelta(days=days),
        end_exclusive=tomorrow,
    )


def _usd(value: Any) -> float:
    return usd(nonnegative_decimal(value if value is not None else 0))


# Legacy records may store amounts in nested cost structures.
# Invalid or missing values remain null instead of becoming zero.
_AMOUNT = {
    "$convert": {
        "input": {
            "$ifNull": [
                "$amount_usd",
                {
                    "$ifNull": [
                        "$cost.total_cost",
                        {
                            "$ifNull": [
                                "$cost.cost.total_cost",
                                "$cost.amount_usd",
                            ]
                        },
                    ]
                },
            ]
        },
        "to": "double",
        "onError": None,
        "onNull": None,
    }
}

_MODEL = {
    "$ifNull": [
        "$model_name",
        {
            "$ifNull": [
                "$cost.model_name",
                "$cost.cost.model_name",
            ]
        },
    ]
}


def _count(condition: Any) -> dict[str, Any]:
    return {"$sum": {"$cond": [condition, 1, 0]}}


def _direct() -> dict[str, Any]:
    return {
        "$and": [
            "$_valid_amount",
            {"$not": ["$_is_rollup"]},
        ]
    }


def _rollup() -> dict[str, Any]:
    return {
        "$and": [
            "$_valid_amount",
            "$_is_rollup",
        ]
    }


def _sum_direct() -> dict[str, Any]:
    return {
        "$sum": {
            "$cond": [
                _direct(),
                "$_amount",
                0,
            ]
        }
    }


def _sum_rollup() -> dict[str, Any]:
    return {
        "$sum": {
            "$cond": [
                _rollup(),
                "$_amount",
                0,
            ]
        }
    }


class CostAnalytics:
    """Tenant-scoped analytics using an async MongoDB collection."""

    def __init__(self, collection: Any):
        self.collection = collection

    @staticmethod
    def _pipeline(
        tenant_id: str,
        window: CostWindow,
        *,
        cost_type: str | None = None,
        model_name: str | None = None,
        workflow_id: str | None = None,
    ) -> list[dict[str, Any]]:

        if not tenant_id or not tenant_id.strip():
            raise ValueError("Authenticated tenant_id is required")

        match: dict[str, Any] = {
            "tenant_id": tenant_id,
            "created_at": {
                "$gte": window.start,
                "$lt": window.end_exclusive,
            },
        }

        if cost_type:
            match["cost_type"] = cost_type

        if workflow_id:
            match["workflow_id"] = workflow_id

        stages: list[dict[str, Any]] = [
            {"$match": match},
            {
                "$addFields": {
                    "_amount": _AMOUNT,
                    "_model": _MODEL,
                    "_currency": {
                        "$ifNull": [
                            "$currency",
                            "USD",
                        ]
                    },
                    "_is_rollup": {
                        "$or": [
                            {
                                "$eq": [
                                    "$is_rollup",
                                    True,
                                ]
                            },
                            {
                                "$eq": [
                                    "$cost_type",
                                    "workflow",
                                ]
                            },
                        ]
                    },
                    "_legacy_derived": {
                        "$eq": [
                            {
                                "$ifNull": [
                                    "$amount_usd",
                                    None,
                                ]
                            },
                            None,
                        ]
                    },
                }
            },
            {
                "$addFields": {
                    "_valid_amount": {
                        "$and": [
                            {
                                "$ne": [
                                    "$_amount",
                                    None,
                                ]
                            },
                            {
                                "$gte": [
                                    "$_amount",
                                    0,
                                ]
                            },
                            {
                                "$eq": [
                                    "$_currency",
                                    "USD",
                                ]
                            },
                        ]
                    }
                }
            },
        ]

        if model_name:
            stages.append({"$match": {"_model": model_name}})

        return stages

    async def summary(
        self,
        tenant_id: str,
        window: CostWindow,
        **filters: Any,
    ) -> dict[str, Any]:

        pipeline = self._pipeline(
            tenant_id,
            window,
            **filters,
        ) + [
            {
                "$group": {
                    "_id": None,
                    "record_count": {"$sum": 1},
                    "direct_event_count": _count(_direct()),
                    "rollup_count": _count("$_is_rollup"),
                    "excluded_amount_count": _count({"$not": ["$_valid_amount"]}),
                    "total_spend_usd": _sum_direct(),
                    "workflow_rollup_usd": _sum_rollup(),
                }
            }
        ]

        cursor = await self.collection.aggregate(pipeline)
        rows = await cursor.to_list(length=1)

        row = rows[0] if rows else {}

        total = _usd(row.get("total_spend_usd"))

        direct_count = int(row.get("direct_event_count", 0))

        return {
            "success": True,
            "currency": "USD",
            "period": window.to_dict(),
            "total_spend_usd": total,
            "average_direct_event_usd": (
                _usd(total / direct_count) if direct_count else 0.0
            ),
            "direct_event_count": direct_count,
            "record_count": int(row.get("record_count", 0)),
            "rollup_count": int(row.get("rollup_count", 0)),
            "workflow_rollup_usd": _usd(row.get("workflow_rollup_usd")),
            "excluded_amount_count": int(row.get("excluded_amount_count", 0)),
            "note": (
                "Recorded cost estimates, not reconciled "
                "provider invoices. Workflow rollups excluded "
                "from total_spend_usd."
            ),
        }

    async def history(
        self,
        tenant_id: str,
        window: CostWindow,
        *,
        page: int = 1,
        page_size: int = 20,
        **filters: Any,
    ) -> dict[str, Any]:

        if page < 1 or not 1 <= page_size <= 100:
            raise ValueError("Invalid history pagination")

        projection = {
            "_id": 1,
            "created_at": 1,
            "cost_type": 1,
            "user_id": 1,
            "trace_id": 1,
            "workflow_id": {
                "$ifNull": [
                    "$workflow_id",
                    None,
                ]
            },
            "model_name": {
                "$ifNull": [
                    "$_model",
                    None,
                ]
            },
            "amount_usd": {
                "$cond": [
                    "$_valid_amount",
                    "$_amount",
                    None,
                ]
            },
            "currency": "$_currency",
            "is_rollup": "$_is_rollup",
            "valid_amount": "$_valid_amount",
            "legacy_derived": "$_legacy_derived",
        }

        pipeline = self._pipeline(
            tenant_id,
            window,
            **filters,
        ) + [
            {
                "$facet": {
                    "items": [
                        {
                            "$sort": {
                                "created_at": -1,
                                "_id": -1,
                            }
                        },
                        {"$skip": (page - 1) * page_size},
                        {"$limit": page_size},
                        {"$project": projection},
                    ],
                    "count": [{"$count": "total"}],
                }
            }
        ]

        cursor = await self.collection.aggregate(pipeline)
        rows = await cursor.to_list(length=1)

        result = (
            rows[0]
            if rows
            else {
                "items": [],
                "count": [],
            }
        )

        items = result.get("items", [])

        for item in items:
            item["record_id"] = str(item.pop("_id"))

            if item.get("amount_usd") is not None:
                item["amount_usd"] = _usd(item["amount_usd"])

        counts = result.get("count", [])

        total = int(counts[0]["total"]) if counts else 0

        return {
            "success": True,
            "currency": "USD",
            "period": window.to_dict(),
            "items": items,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": (total + page_size - 1) // page_size,
            },
        }

    async def trends(
        self,
        tenant_id: str,
        window: CostWindow,
        **filters: Any,
    ) -> dict[str, Any]:

        pipeline = self._pipeline(
            tenant_id,
            window,
            **filters,
        ) + [
            {
                "$group": {
                    "_id": {
                        "$dateToString": {
                            "format": "%Y-%m-%d",
                            "date": "$created_at",
                            "timezone": "UTC",
                        }
                    },
                    "total_spend_usd": _sum_direct(),
                    "direct_event_count": _count(_direct()),
                    "workflow_rollup_usd": _sum_rollup(),
                }
            },
            {"$sort": {"_id": 1}},
        ]

        cursor = await self.collection.aggregate(pipeline)
        rows = await cursor.to_list(length=window.days)

        by_day = {row["_id"]: row for row in rows}

        points = []

        for i in range(window.days):
            day = (window.start + timedelta(days=i)).date().isoformat()

            row = by_day.get(day, {})

            points.append(
                {
                    "date": day,
                    "total_spend_usd": _usd(row.get("total_spend_usd")),
                    "direct_event_count": int(
                        row.get(
                            "direct_event_count",
                            0,
                        )
                    ),
                    "workflow_rollup_usd": _usd(row.get("workflow_rollup_usd")),
                }
            )

        return {
            "success": True,
            "currency": "USD",
            "period": window.to_dict(),
            "granularity": "day",
            "points": points,
        }

    async def breakdown(
        self,
        tenant_id: str,
        window: CostWindow,
        *,
        group_by: str = "cost_type",
        limit: int = 20,
        **filters: Any,
    ) -> dict[str, Any]:

        group_fields = {
            "cost_type": {
                "$ifNull": [
                    "$cost_type",
                    "unknown",
                ]
            },
            "model": {
                "$ifNull": [
                    "$_model",
                    "unattributed",
                ]
            },
            "workflow": {
                "$ifNull": [
                    "$workflow_id",
                    "unattributed",
                ]
            },
        }

        if group_by not in group_fields:
            raise ValueError("group_by must be cost_type, model or workflow")

        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")

        pipeline = self._pipeline(
            tenant_id,
            window,
            **filters,
        ) + [
            {
                "$group": {
                    "_id": group_fields[group_by],
                    "total_spend_usd": _sum_direct(),
                    "workflow_rollup_usd": _sum_rollup(),
                    "direct_event_count": _count(_direct()),
                    "record_count": {"$sum": 1},
                }
            },
            {
                "$sort": {
                    "total_spend_usd": -1,
                    "_id": 1,
                }
            },
            {"$limit": limit},
        ]

        cursor = await self.collection.aggregate(pipeline)
        rows = await cursor.to_list(length=limit)

        return {
            "success": True,
            "currency": "USD",
            "period": window.to_dict(),
            "group_by": group_by,
            "limit": limit,
            "items": [
                {
                    "name": str(row["_id"]),
                    "total_spend_usd": _usd(row.get("total_spend_usd")),
                    "workflow_rollup_usd": _usd(row.get("workflow_rollup_usd")),
                    "direct_event_count": int(
                        row.get(
                            "direct_event_count",
                            0,
                        )
                    ),
                    "record_count": int(
                        row.get(
                            "record_count",
                            0,
                        )
                    ),
                }
                for row in rows
            ],
        }
