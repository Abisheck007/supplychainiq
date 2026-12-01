"""Phase D regression tests. Default tests never write to a real database."""

from datetime import datetime, timedelta, timezone
from importlib import import_module
from unittest.mock import AsyncMock, Mock
import os
from uuid import uuid4

from bson import ObjectId
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import pytest

from app.evaluation.workspace import (
    make_window,
    workspace_pipeline,
    load_workspace,
    load_feedback_summary,
)

api = import_module("app.api.v1.evaluations")
USER = {"user_id": "user-a", "tenant_id": "tenant-a", "role": "analyst"}
OID = "6ac9e65755df429742d2d217"


def aggregate_mock(rows):
    return Mock(
        aggregate=AsyncMock(return_value=Mock(to_list=AsyncMock(return_value=rows)))
    )


def client_for(monkeypatch, database, user=USER):
    app = FastAPI()
    app.include_router(api.router, prefix="/api/v1")

    async def authenticated():
        if user is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return user

    app.dependency_overrides[api.get_current_user] = authenticated
    monkeypatch.setattr(api.MongoDB, "get_database", staticmethod(lambda: database))
    return TestClient(app)


def test_utc_window_includes_today():
    start, end = make_window(
        7, datetime(2026, 12, 1, 1, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    )
    assert start == datetime(2026, 11, 24, tzinfo=timezone.utc)
    assert end == datetime(2026, 12, 1, tzinfo=timezone.utc)


@pytest.mark.parametrize("days", [0, 366, True, 1.5])
def test_invalid_window(days):
    with pytest.raises(ValueError):
        make_window(days)


def test_workspace_pipeline_scope_filters_and_pagination():
    start, end = make_window(30)
    pipeline = workspace_pipeline(
        "tenant-a", start, end, kind="agent", gate="failed", page=3, page_size=10
    )
    assert pipeline[0] == {
        "$match": {
            "tenant_id": "tenant-a",
            "created_at": {"$gte": start, "$lt": end},
            "evaluation_type": "agent",
        }
    }
    assert pipeline[1] == {"$sort": {"created_at": -1, "_id": -1}}
    assert pipeline[-2] == {"$match": {"gate": "failed"}}
    assert pipeline[-1]["$facet"]["history"] == [{"$skip": 20}, {"$limit": 10}]
    projection = pipeline[2]["$project"]
    assert (
        "input" not in projection
        and "result" not in projection
        and "user_id" not in projection
    )
    assert "$result.quality_gate.passed" in str(projection["gate"])
    assert "$result.passed" not in str(projection["gate"])


@pytest.mark.parametrize("tenant", [None, "", " ", {}])
def test_invalid_tenant(tenant):
    start, end = make_window(7)
    with pytest.raises(ValueError):
        workspace_pipeline(tenant, start, end)


@pytest.mark.asyncio
async def test_empty_workspace_is_not_zero_score():
    collection = aggregate_mock(
        [{"summary": [], "trends": [], "by_type": [], "by_agent": [], "history": []}]
    )
    result = await load_workspace(collection, "tenant-a", days=7)
    assert result["summary"] == {
        "count": 0,
        "scored": 0,
        "average_score": None,
        "passed": 0,
        "failed": 0,
        "unknown": 0,
        "pass_rate": None,
    }
    assert len(result["trends"]) == 7
    assert all(point["average_score"] is None for point in result["trends"])
    assert result["pagination"]["total_pages"] == 0
    assert collection.aggregate.call_args.kwargs["maxTimeMS"] > 0


@pytest.mark.asyncio
async def test_summary_and_history_distinguish_unknown_from_failure():
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    day = now.date().isoformat()
    stats = {
        "count": 3,
        "scored": 2,
        "average_score": 0.5,
        "passed": 1,
        "failed": 1,
        "unknown": 1,
    }
    collection = aggregate_mock(
        [
            {
                "summary": [stats],
                "trends": [{"_id": day, **stats}],
                "by_type": [{"_id": "agent", **stats}],
                "by_agent": [{"_id": "inventory_agent", **stats}],
                "history": [
                    {
                        "_id": ObjectId(OID),
                        "created_at": now,
                        "evaluation_type": "agent",
                        "score": 0.0,
                        "gate": "failed",
                        "agent": "inventory_agent",
                        "evidence_source": "client_submitted",
                    }
                ],
            }
        ]
    )
    result = await load_workspace(collection, "tenant-a", days=7)
    assert result["summary"]["pass_rate"] == 0.5
    assert result["summary"]["unknown"] == 1
    assert result["history"][0]["score"] == 0
    assert result["history"][0]["created_at"].endswith("+00:00")
    assert result["history"][0]["evaluation_id"] == OID
    assert result["trends"][-1]["average_score"] == 0.5


@pytest.mark.asyncio
async def test_feedback_summary_uses_exact_tenant_and_evaluation():
    collection = aggregate_mock([{"count": 3, "rated": 2, "average_rating": 4.5}])
    result = await load_feedback_summary(collection, "tenant-a", OID)
    assert result == {"success": True, "count": 3, "rated": 2, "average_rating": 4.5}
    assert collection.aggregate.call_args.args[0][0] == {
        "$match": {"tenant_id": "tenant-a", "evaluation_id": OID}
    }


def test_workspace_http_static_route_and_authenticated_scope(monkeypatch):
    collection = aggregate_mock([])
    with client_for(monkeypatch, {"evaluations": collection}) as client:
        response = client.get(
            "/api/v1/evaluations/workspace?days=7&evaluation_type=agent&gate=passed&tenant_id=tenant-b"
        )
    assert response.status_code == 200
    assert response.json()["summary"]["count"] == 0
    assert (
        collection.aggregate.call_args.args[0][0]["$match"]["tenant_id"] == "tenant-a"
    )


@pytest.mark.parametrize(
    "query",
    [
        "days=0",
        "days=366",
        "page=0",
        "page=1001",
        "page_size=51",
        "evaluation_type=bogus",
        "gate=bogus",
    ],
)
def test_workspace_http_rejects_invalid_filters(monkeypatch, query):
    collection = aggregate_mock([])
    with client_for(monkeypatch, {"evaluations": collection}) as client:
        response = client.get("/api/v1/evaluations/workspace?" + query)
    assert response.status_code == 422
    collection.aggregate.assert_not_called()


@pytest.mark.parametrize(
    "user,status",
    [(None, 401), ({"user_id": "u"}, 403), ({"tenant_id": "tenant-a"}, 401)],
)
def test_workspace_requires_identity(monkeypatch, user, status):
    collection = aggregate_mock([])
    with client_for(monkeypatch, {"evaluations": collection}, user) as client:
        response = client.get("/api/v1/evaluations/workspace")
    assert response.status_code == status
    collection.aggregate.assert_not_called()


def test_workspace_database_error_sanitized(monkeypatch):
    collection = Mock(
        aggregate=AsyncMock(side_effect=RuntimeError("private DB credentials"))
    )
    with client_for(monkeypatch, {"evaluations": collection}) as client:
        response = client.get("/api/v1/evaluations/workspace")
    assert response.status_code == 500
    assert response.json() == {"detail": "Evaluation workspace unavailable"}


def test_foreign_feedback_summary_cannot_access_feedback(monkeypatch):
    evaluations = Mock(find_one=AsyncMock(return_value=None))
    feedback = aggregate_mock([])
    with client_for(
        monkeypatch, {"evaluations": evaluations, "evaluation_feedback": feedback}
    ) as client:
        response = client.get(f"/api/v1/evaluations/{OID}/feedback")
    assert response.status_code == 404
    assert evaluations.find_one.call_args.args[0] == {
        "_id": ObjectId(OID),
        "tenant_id": "tenant-a",
    }
    feedback.aggregate.assert_not_called()


def test_owned_feedback_summary_and_original_detail_route(monkeypatch):
    evaluations = Mock(
        find_one=AsyncMock(
            side_effect=[
                {"_id": ObjectId(OID)},
                {"_id": ObjectId(OID), "tenant_id": "tenant-a"},
            ]
        )
    )
    feedback = aggregate_mock([{"count": 1, "rated": 1, "average_rating": 4.0}])
    with client_for(
        monkeypatch, {"evaluations": evaluations, "evaluation_feedback": feedback}
    ) as client:
        response = client.get(f"/api/v1/evaluations/{OID}/feedback")
        detail = client.get(f"/api/v1/evaluations/{OID}")
    assert response.status_code == 200 and response.json()["average_rating"] == 4.0
    assert detail.status_code == 200 and detail.json()["evaluation"]["_id"] == OID


def test_invalid_feedback_id_rejected(monkeypatch):
    with client_for(monkeypatch, {}) as client:
        response = client.get("/api/v1/evaluations/not-an-id/feedback")
    assert response.status_code == 400


def test_run_keeps_result_and_marks_submitted_evidence(monkeypatch):
    result = {"success": True, "score": 1.0, "passed": True}
    engine = AsyncMock(return_value=result)
    monkeypatch.setattr(api.evaluation_engine, "evaluate", engine)
    evaluation = Mock(
        insert_one=AsyncMock(return_value=Mock(inserted_id=ObjectId(OID)))
    )
    with client_for(monkeypatch, {"evaluations": evaluation}) as client:
        response = client.post(
            "/api/v1/evaluations/run",
            json={
                "evaluation_type": "answer",
                "data": {"expected_answer": "250", "actual_answer": "250"},
                "trace_id": "caller-reference",
            },
        )
    assert response.status_code == 200 and response.json() == {
        **result,
        "evaluation_id": OID,
    }
    stored = evaluation.insert_one.call_args.args[0]
    assert (
        stored["tenant_id"] == "tenant-a"
        and stored["evidence_source"] == "client_submitted"
    )
    assert stored["trace_id"] == "caller-reference"
    assert stored.get("execution_trace_id") != "caller-reference"


@pytest.mark.parametrize(
    "kind,data,score",
    [
        ("answer", {"expected_answer": "250", "actual_answer": ""}, 0.0),
        ("rag", {"query": "stock", "answer": "stock", "contexts": ["stock 250"]}, 1.0),
        (
            "agent",
            {
                "expected_agent": "inventory_agent",
                "actual_agent": "inventory_agent",
                "expected_tools": ["get_inventory"],
                "actual_tools": ["get_inventory"],
                "success": False,
            },
            0.8,
        ),
        (
            "workflow",
            {
                "expected_steps": ["inventory", "supplier"],
                "completed_steps": ["inventory"],
                "failed_steps": ["supplier"],
            },
            0.3,
        ),
        (
            "business",
            {"expected_conditions": {"quantity": 250}, "result": {"quantity": 200}},
            0.0,
        ),
    ],
)
def test_all_five_workspace_payloads_use_real_evaluators(
    monkeypatch, kind, data, score
):
    collection = Mock(
        insert_one=AsyncMock(return_value=Mock(inserted_id=ObjectId(OID)))
    )
    with client_for(monkeypatch, {"evaluations": collection}) as client:
        response = client.post(
            "/api/v1/evaluations/run", json={"evaluation_type": kind, "data": data}
        )
    assert response.status_code == 200
    assert response.json()["score"] == score
    assert response.json()["quality_gate"]["passed"] is (score >= 0.7)
    assert collection.insert_one.call_args.args[0]["input"] == data


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("SCI_PHASE_D_TEST_MONGO_URI"),
    reason="Opt-in disposable MongoDB integration test",
)
async def test_real_mongo_workspace_and_feedback():
    # Explicitly opt in using an isolated development MongoDB server only.
    # This creates a uniquely named temporary DB and deletes only that database.
    from pymongo import AsyncMongoClient

    client = AsyncMongoClient(
        os.environ["SCI_PHASE_D_TEST_MONGO_URI"], serverSelectionTimeoutMS=5000
    )
    name = "sci_phase_d_test_" + uuid4().hex
    database = client[name]
    try:
        now = datetime.now(timezone.utc)

        def doc(tenant, score, gate, kind="agent"):
            return {
                "tenant_id": tenant,
                "created_at": now,
                "evaluation_type": kind,
                "input": {"actual_agent": "inventory_agent"},
                "result": {"score": score, "quality_gate": {"passed": gate}},
            }

        a = await database.evaluations.insert_many(
            [
                doc("tenant-a", 1, True),
                doc("tenant-a", 0, False),
                doc("tenant-a", "0.9", None),
                doc("tenant-b", 1, True),
                doc("tenant-a", float("nan"), None),
                doc("tenant-a", float("inf"), None),
            ]
        )
        await database.evaluations.insert_one(
            {**doc("tenant-a", 1, True), "created_at": now - timedelta(days=40)}
        )
        data = await load_workspace(
            database.evaluations, "tenant-a", days=7, page_size=2
        )
        assert data["summary"]["count"] == 5 and data["summary"]["scored"] == 2
        assert (
            data["summary"]["average_score"] == 0.5
            and data["summary"]["pass_rate"] == 0.5
        )
        assert data["summary"]["unknown"] == 3 and len(data["history"]) == 2
        assert data["by_agent"][0]["name"] == "inventory_agent"
        assert len(data["trends"]) == 7 and data["trends"][-1]["count"] == 5
        filtered = await load_workspace(
            database.evaluations, "tenant-a", days=7, gate="failed"
        )
        assert (
            filtered["summary"]["count"] == 1
            and filtered["summary"]["average_score"] == 0
        )
        eid = str(a.inserted_ids[0])
        await database.evaluation_feedback.insert_many(
            [
                {"tenant_id": "tenant-a", "evaluation_id": eid, "rating": 4},
                {"tenant_id": "tenant-a", "evaluation_id": eid, "rating": 5},
                {"tenant_id": "tenant-b", "evaluation_id": eid, "rating": 1},
            ]
        )
        feedback = await load_feedback_summary(
            database.evaluation_feedback, "tenant-a", eid
        )
        assert feedback["count"] == 2 and feedback["average_rating"] == 4.5
    finally:
        try:
            await client.drop_database(name)
        finally:
            await client.close()
