"""Phase 3 unit tests. No MongoDB server required."""

import asyncio
from datetime import datetime, timezone

import pytest

from app.cost.cost_analytics import (
    CostAnalytics,
    make_cost_window,
)


class FakeCursor:
    def __init__(self, rows):
        self.rows = rows

    async def to_list(self, length=None):
        return self.rows if length is None else self.rows[:length]


class FakeCollection:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    async def aggregate(self, stages):
        self.calls.append(stages)
        return FakeCursor(self.responses.pop(0))


def window(days=3):
    return make_cost_window(
        days,
        datetime(
            2026,
            11,
            20,
            15,
            tzinfo=timezone.utc,
        ),
    )


def test_utc_window_includes_today():
    value = window(3)

    assert value.start.isoformat() == ("2026-11-18T00:00:00+00:00")

    assert value.end_exclusive.isoformat() == ("2026-11-21T00:00:00+00:00")

    with pytest.raises(ValueError):
        make_cost_window(366)


def test_summary_uses_tenant_match_and_excludes_rollups():
    fake = FakeCollection(
        [
            [
                {
                    "record_count": 4,
                    "direct_event_count": 2,
                    "rollup_count": 1,
                    "excluded_amount_count": 1,
                    "total_spend_usd": 0.75,
                    "workflow_rollup_usd": 1.25,
                }
            ]
        ]
    )

    result = asyncio.run(
        CostAnalytics(fake).summary(
            "tenant_A",
            window(),
        )
    )

    assert result["total_spend_usd"] == 0.75
    assert result["average_direct_event_usd"] == 0.375
    assert result["workflow_rollup_usd"] == 1.25

    assert fake.calls[0][0]["$match"]["tenant_id"] == "tenant_A"

    rollup_logic = fake.calls[0][1]["$addFields"]["_is_rollup"]

    assert {"$eq": ["$cost_type", "workflow"]} in rollup_logic["$or"]


def test_history_is_paginated_and_keeps_legacy_values():
    fake = FakeCollection(
        [
            [
                {
                    "items": [
                        {
                            "_id": "mock_id",
                            "amount_usd": 0.3,
                            "legacy_derived": True,
                        }
                    ],
                    "count": [{"total": 21}],
                }
            ]
        ]
    )

    result = asyncio.run(
        CostAnalytics(fake).history(
            "tenant_A",
            window(),
            page=2,
            page_size=10,
        )
    )

    assert result["items"][0]["record_id"] == "mock_id"

    assert result["items"][0]["legacy_derived"] is True

    assert result["pagination"]["total_pages"] == 3

    assert fake.calls[0][-1]["$facet"]["items"][1] == {"$skip": 10}


def test_trends_fill_missing_days():
    fake = FakeCollection(
        [
            [
                {
                    "_id": "2026-11-19",
                    "total_spend_usd": 0.8,
                    "direct_event_count": 2,
                    "workflow_rollup_usd": 0.0,
                }
            ]
        ]
    )

    result = asyncio.run(
        CostAnalytics(fake).trends(
            "tenant_A",
            window(),
        )
    )

    assert [row["date"] for row in result["points"]] == [
        "2026-11-18",
        "2026-11-19",
        "2026-11-20",
    ]

    assert [row["total_spend_usd"] for row in result["points"]] == [
        0.0,
        0.8,
        0.0,
    ]


def test_breakdown_and_filters():
    fake = FakeCollection(
        [
            [
                {
                    "_id": "gpt-4o-mini",
                    "total_spend_usd": 0.6,
                    "workflow_rollup_usd": 0.0,
                    "direct_event_count": 2,
                    "record_count": 2,
                }
            ]
        ]
    )

    result = asyncio.run(
        CostAnalytics(fake).breakdown(
            "tenant_A",
            window(),
            group_by="model",
            cost_type="llm",
            model_name="gpt-4o-mini",
            limit=10,
        )
    )

    assert result["items"][0]["name"] == "gpt-4o-mini"

    stages = fake.calls[0]

    assert stages[0]["$match"]["cost_type"] == "llm"

    assert {"$match": {"_model": "gpt-4o-mini"}} in stages

    with pytest.raises(ValueError):
        asyncio.run(
            CostAnalytics(FakeCollection([])).breakdown(
                "tenant_A",
                window(),
                group_by="invalid",
            )
        )


def test_tenant_required():
    with pytest.raises(ValueError):
        asyncio.run(
            CostAnalytics(FakeCollection([])).summary(
                "",
                window(),
            )
        )
