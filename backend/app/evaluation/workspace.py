"""Bounded, tenant-scoped evaluation analytics. No execution or writes here."""

from datetime import datetime, timedelta, timezone
from typing import Any, Literal

EvaluationKind = Literal["answer", "rag", "agent", "workflow", "business"]
GateFilter = Literal["passed", "failed", "unknown"]
KINDS = ("answer", "rag", "agent", "workflow", "business")
MAX_PAGES = 1000
QUERY_TIMEOUT_MS = 15000


def make_window(days: int, now: datetime | None = None) -> tuple[datetime, datetime]:
    if type(days) is not int or not 1 <= days <= 365:
        raise ValueError("days must be between 1 and 365")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    end = now.astimezone(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    ) + timedelta(days=1)
    return end - timedelta(days=days), end


def _tenant(tenant_id: str) -> None:
    if not isinstance(tenant_id, str) or not tenant_id.strip():
        raise ValueError("Tenant required")


def _score() -> dict:
    # Do not treat strings, booleans, missing values or non-finite numbers as scores.
    s = "$result.score"
    return {
        "$cond": [
            {"$and": [{"$isNumber": s}, {"$gte": [s, 0]}, {"$lte": [s, 1]}]},
            {"$convert": {"input": s, "to": "double", "onError": None, "onNull": None}},
            None,
        ]
    }


def _gate() -> dict:
    # The stored quality gate, not result.passed or a recalculated threshold.
    g = "$result.quality_gate.passed"
    return {
        "$cond": [
            {"$eq": [{"$type": g}, "bool"]},
            {"$cond": [g, "passed", "failed"]},
            "unknown",
        ]
    }


def _agent() -> dict:
    # Input evidence is caller-reported. Limit the displayed labels, not the score.
    a = "$input.actual_agent"
    return {
        "$cond": [
            {
                "$and": [
                    {"$eq": ["$evaluation_type", "agent"]},
                    {"$eq": [{"$type": a}, "string"]},
                ]
            },
            {
                "$cond": [
                    {
                        "$and": [
                            {"$gt": [{"$strLenCP": a}, 0]},
                            {"$lte": [{"$strLenCP": a}, 128]},
                        ]
                    },
                    a,
                    None,
                ]
            },
            None,
        ]
    }


def _count(condition: Any) -> dict:
    return {"$sum": {"$cond": [condition, 1, 0]}}


def _group(key: Any) -> dict:
    return {
        "$group": {
            "_id": key,
            "count": {"$sum": 1},
            "scored": _count({"$ne": ["$score", None]}),
            "average_score": {"$avg": "$score"},
            "passed": _count({"$eq": ["$gate", "passed"]}),
            "failed": _count({"$eq": ["$gate", "failed"]}),
            "unknown": _count({"$eq": ["$gate", "unknown"]}),
        }
    }


def workspace_pipeline(
    tenant_id: str,
    start: datetime,
    end: datetime,
    *,
    kind: EvaluationKind | None = None,
    gate: GateFilter | None = None,
    page: int = 1,
    page_size: int = 10
) -> list[dict]:
    _tenant(tenant_id)
    if kind is not None and kind not in KINDS:
        raise ValueError("Unsupported evaluation type")
    if gate is not None and gate not in ("passed", "failed", "unknown"):
        raise ValueError("Unsupported gate filter")
    if (
        type(page) is not int
        or not 1 <= page <= MAX_PAGES
        or type(page_size) is not int
        or not 1 <= page_size <= 50
    ):
        raise ValueError("Invalid pagination")
    match: dict[str, Any] = {
        "tenant_id": tenant_id,
        "created_at": {"$gte": start, "$lt": end},
    }
    if kind is not None:
        match["evaluation_type"] = kind
    pipeline: list[dict] = [
        {"$match": match},
        # Index-backed order with deterministic tie-breaking for history.
        {"$sort": {"created_at": -1, "_id": -1}},
        {
            "$project": {
                "created_at": 1,
                "evaluation_type": {
                    "$cond": [
                        {"$in": ["$evaluation_type", list(KINDS)]},
                        "$evaluation_type",
                        "other",
                    ]
                },
                "score": _score(),
                "gate": _gate(),
                "agent": _agent(),
                "evidence_source": {
                    "$cond": [
                        {"$eq": ["$evidence_source", "client_submitted"]},
                        "client_submitted",
                        "legacy_unverified",
                    ]
                },
            }
        },
    ]
    if gate is not None:
        pipeline.append({"$match": {"gate": gate}})
    pipeline.append(
        {
            "$facet": {
                "summary": [_group(None)],
                "trends": [
                    _group(
                        {
                            "$dateToString": {
                                "format": "%Y-%m-%d",
                                "date": "$created_at",
                                "timezone": "UTC",
                            }
                        }
                    ),
                    {"$sort": {"_id": 1}},
                ],
                "by_type": [_group("$evaluation_type"), {"$sort": {"_id": 1}}],
                "by_agent": [
                    {"$match": {"agent": {"$ne": None}}},
                    _group("$agent"),
                    {"$sort": {"count": -1, "_id": 1}},
                    {"$limit": 12},
                ],
                "history": [{"$skip": (page - 1) * page_size}, {"$limit": page_size}],
            }
        }
    )
    return pipeline


def _stats(row: dict | None = None) -> dict:
    row = row or {}
    passed, failed = row.get("passed", 0), row.get("failed", 0)
    graded = passed + failed
    return {
        "count": row.get("count", 0),
        "scored": row.get("scored", 0),
        "average_score": row.get("average_score"),
        "passed": passed,
        "failed": failed,
        "unknown": row.get("unknown", 0),
        "pass_rate": passed / graded if graded else None,
    }


def _utc(value: datetime) -> str:
    # PyMongo often decodes BSON datetimes as naive UTC by default.
    return (
        value.replace(tzinfo=timezone.utc)
        if value.tzinfo is None
        else value.astimezone(timezone.utc)
    ).isoformat()


async def load_workspace(
    collection: Any,
    tenant_id: str,
    *,
    days: int = 30,
    kind: EvaluationKind | None = None,
    gate: GateFilter | None = None,
    page: int = 1,
    page_size: int = 10
) -> dict:
    start, end = make_window(days)
    pipeline = workspace_pipeline(
        tenant_id, start, end, kind=kind, gate=gate, page=page, page_size=page_size
    )
    cursor = await collection.aggregate(pipeline, maxTimeMS=QUERY_TIMEOUT_MS)
    rows = await cursor.to_list(length=1)
    row = rows[0] if rows else {}
    summary = _stats((row.get("summary") or [{}])[0])
    total = summary["count"]
    trends = {r["_id"]: _stats(r) for r in row.get("trends", [])}
    return {
        "success": True,
        "period": {"days": days, "start": _utc(start), "end_exclusive": _utc(end)},
        "summary": summary,
        "trends": [
            {"date": day, **trends.get(day, _stats())}
            for day in [
                (start + timedelta(days=i)).date().isoformat() for i in range(days)
            ]
        ],
        "by_type": [{"name": r["_id"], **_stats(r)} for r in row.get("by_type", [])],
        "by_agent": [{"name": r["_id"], **_stats(r)} for r in row.get("by_agent", [])],
        "history": [
            {
                "evaluation_id": str(r["_id"]),
                "created_at": _utc(r["created_at"]),
                "evaluation_type": r["evaluation_type"],
                "score": r.get("score"),
                "gate": r["gate"],
                "agent": r.get("agent"),
                "evidence_source": r["evidence_source"],
            }
            for r in row.get("history", [])
        ],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": (total + page_size - 1) // page_size,
            "max_page": min(MAX_PAGES, (total + page_size - 1) // page_size),
        },
    }


async def load_feedback_summary(
    collection: Any, tenant_id: str, evaluation_id: str
) -> dict:
    _tenant(tenant_id)
    # A route must verify evaluation ownership before invoking this helper.
    pipeline = [
        {"$match": {"tenant_id": tenant_id, "evaluation_id": evaluation_id}},
        {
            "$project": {
                "rating": {
                    "$cond": [
                        {
                            "$and": [
                                {"$in": [{"$type": "$rating"}, ["int", "long"]]},
                                {"$gte": ["$rating", 1]},
                                {"$lte": ["$rating", 5]},
                            ]
                        },
                        "$rating",
                        None,
                    ]
                }
            }
        },
        {
            "$group": {
                "_id": None,
                "count": {"$sum": 1},
                "rated": _count({"$ne": ["$rating", None]}),
                "average_rating": {"$avg": "$rating"},
            }
        },
    ]
    cursor = await collection.aggregate(pipeline, maxTimeMS=QUERY_TIMEOUT_MS)
    rows = await cursor.to_list(length=1)
    row = rows[0] if rows else {}
    return {
        "success": True,
        "count": row.get("count", 0),
        "rated": row.get("rated", 0),
        "average_rating": row.get("average_rating"),
    }
