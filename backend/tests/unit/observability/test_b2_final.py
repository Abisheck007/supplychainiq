"""Focused regression tests for local embeddings and recorded-cost integrity."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, AsyncMock
import sys

import pytest
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.api.v1 import costs
from app.observability import embedding as telemetry
from app.schemas.costs import CostRecordRequest

USER = {"tenant_id": "tenant-a", "user_id": "user-a", "role": "admin"}
INDEX = {
    "key": [("tenant_id", 1), ("idempotency_key", 1)],
    "unique": True,
    "partialFilterExpression": {"idempotency_key": {"$type": "string"}},
}


@pytest.fixture
def store(monkeypatch):
    collection = SimpleNamespace(
        index_information=AsyncMock(return_value={"cost-key": INDEX}),
        find_one=AsyncMock(return_value=None),
        insert_one=AsyncMock(return_value=SimpleNamespace(inserted_id="record-1")),
    )
    workflows = SimpleNamespace(find_one=AsyncMock(return_value={"_id": "wf"}))
    monkeypatch.setattr(
        costs.MongoDB,
        "get_database",
        lambda: {"cost_records": collection, "workflows": workflows},
    )
    emit = Mock()
    monkeypatch.setattr(costs, "record_cost_metric", emit)
    return collection, workflows, emit


def payload(**kwargs):
    return CostRecordRequest(cost_type="tool", cost_data={"total_cost": 0.25}, **kwargs)


@pytest.mark.asyncio
async def test_cost_insert_and_replay(store):
    collection, _, emit = store
    request = payload(idempotency_key="cost-event-1")
    first = await costs.record_cost(request, USER)
    saved = collection.insert_one.call_args.args[0]
    assert saved["cost_source"] == "client_reported_estimate"
    assert saved["tenant_id"] == "tenant-a"
    assert first["created"] is True
    emit.assert_called_once_with(cost_type="tool", amount=0.25, model_name=None)
    collection.find_one.return_value = saved
    assert (await costs.record_cost(request, USER))["created"] is False
    assert collection.insert_one.await_count == 1
    assert emit.call_count == 1


@pytest.mark.asyncio
async def test_changed_payload_conflict(store):
    collection, _, emit = store
    collection.find_one.return_value = {"request_hash": "different"}
    with pytest.raises(HTTPException) as error:
        await costs.record_cost(payload(idempotency_key="same"), USER)
    assert error.value.status_code == 409
    collection.insert_one.assert_not_awaited()
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_concurrent_duplicate_not_counted(store):
    collection, _, emit = store
    request = payload(idempotency_key="same")
    saved = {"_id": "winner", "request_hash": costs._request_hash("tool", request)}
    collection.find_one.side_effect = [None, saved]
    collection.insert_one.side_effect = DuplicateKeyError("collision")
    assert await costs.record_cost(request, USER) == {
        "success": True,
        "record_id": "winner",
        "created": False,
    }
    emit.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "index",
    [
        {},
        {"key": INDEX["key"], "unique": False},
        {**INDEX, "partialFilterExpression": {"tenant_id": "tenant-b"}},
    ],
)
async def test_keyed_cost_refuses_unprotected_writes(store, index):
    collection, _, emit = store
    collection.index_information.return_value = {"wrong": index}
    with pytest.raises(HTTPException) as error:
        await costs.record_cost(payload(idempotency_key="same"), USER)
    assert error.value.status_code == 503
    collection.insert_one.assert_not_awaited()
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_workflow_rollup_not_emitted(store):
    collection, _, emit = store
    request = CostRecordRequest(cost_type="workflow", cost_data={"total_cost": 5})
    await costs.record_cost(request, USER)
    assert collection.insert_one.call_args.args[0]["is_rollup"] is True
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_custom_category_and_model_are_bounded_in_metrics(store):
    collection, _, emit = store
    request = CostRecordRequest(
        cost_type="custom-private-category",
        cost_data={"total_cost": 1, "model_name": "private-model-id"},
    )
    await costs.record_cost(request, USER)
    assert (
        collection.insert_one.call_args.args[0]["cost_type"]
        == "custom-private-category"
    )
    assert collection.insert_one.call_args.args[0]["model_name"] == "private-model-id"
    emit.assert_called_once_with(cost_type="other", amount=1, model_name="other")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "cost_type,data,key",
    [
        ("Workflow", {"total_cost": 1}, None),
        ("tool", {"total_cost": 1}, "   "),
        ("tool", {"total_cost": 1, "model_name": {"not": "string"}}, None),
        ("tool", {"total_cost": 1, "currency": "INR"}, None),
        ("tool", {"total_cost": 1, "amount_usd": 2}, None),
    ],
)
async def test_bad_cost_context_refused(store, cost_type, data, key):
    collection, _, emit = store
    with pytest.raises(HTTPException) as error:
        await costs.record_cost(
            CostRecordRequest(cost_type=cost_type, cost_data=data, idempotency_key=key),
            USER,
        )
    assert error.value.status_code == 422
    collection.insert_one.assert_not_awaited()
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_workflow_reference_stays_tenant_scoped(store):
    collection, workflows, emit = store
    workflows.find_one.return_value = None
    with pytest.raises(HTTPException) as error:
        await costs.record_cost(payload(workflow_id="another-tenant"), USER)
    assert error.value.status_code == 422
    assert workflows.find_one.call_args.args[0] == {
        "tenant_id": "tenant-a",
        "workflow_id": "another-tenant",
    }
    collection.insert_one.assert_not_awaited()
    emit.assert_not_called()


@pytest.mark.asyncio
async def test_metric_failure_does_not_undo_cost(store):
    collection, _, emit = store
    emit.side_effect = RuntimeError("metric failure")
    assert (await costs.record_cost(payload(), USER))["created"] is True
    collection.insert_one.assert_awaited_once()


@pytest.fixture
def embedding(monkeypatch):
    # Load only this file with a fake SentenceTransformer. No downloads and no
    # replacement of the application's actual cached embedding module.
    fake_model = Mock()
    fake_package = ModuleType("sentence_transformers")
    fake_package.SentenceTransformer = Mock(return_value=fake_model)
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_package)
    path = (
        Path(__file__).resolve().parents[3]
        / "app/knowledge/embeddings/embedding_service.py"
    )
    spec = importlib.util.spec_from_file_location("_b2_embedding_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    instruments = [Mock(), Mock(), Mock()]
    for name, mock in zip(
        ("embedding_calls", "embedding_inputs", "embedding_duration"), instruments
    ):
        monkeypatch.setattr(telemetry, name, mock)
    return module.embedding_service, fake_model, *instruments


def test_single_embedding_records_actual_encode_only(embedding):
    service, model, calls, inputs, duration = embedding
    model.encode.return_value.tolist.return_value = [0.1, 0.2]
    assert service.embed_text("private test text") == [0.1, 0.2]
    model.encode.assert_called_once_with("private test text", normalize_embeddings=True)
    labels = calls.add.call_args.args[1]
    assert labels == {
        "embedding.model": "all-MiniLM-L6-v2",
        "embedding.operation": "query",
        "embedding.outcome": "success",
    }
    assert inputs.add.call_args.args[0] == 1
    assert duration.record.call_count == 1


def test_batch_counts_inputs_not_calls(embedding):
    service, model, calls, inputs, _ = embedding
    model.encode.return_value.tolist.return_value = [[1.0], [2.0]]
    assert service.embed_documents(["a", "b"]) == [[1.0], [2.0]]
    calls.add.assert_called_once()
    assert inputs.add.call_args.args[0] == 2


def test_empty_inputs_do_not_count(embedding):
    service, model, calls, inputs, duration = embedding
    assert service.embed_documents([]) == []
    with pytest.raises(ValueError):
        service.embed_text("")
    model.encode.assert_not_called()
    calls.add.assert_not_called()
    inputs.add.assert_not_called()
    duration.record.assert_not_called()


def test_failed_embedding_preserves_error(embedding):
    service, model, calls, inputs, duration = embedding
    model.encode.side_effect = RuntimeError("private input in error")
    with pytest.raises(RuntimeError, match="private input"):
        service.embed_text("private input")
    assert calls.add.call_args.args[1]["embedding.outcome"] == "error"
    inputs.add.assert_not_called()
    duration.record.assert_called_once()


def test_metric_failure_does_not_break_embedding(embedding):
    service, model, calls, inputs, duration = embedding
    model.encode.return_value.tolist.return_value = [1.0]
    calls.add.side_effect = RuntimeError("metric unavailable")
    assert service.embed_text("test") == [1.0]
    inputs.add.assert_called_once()
    duration.record.assert_called_once()


def test_sdk_records_embedding_only_and_redacts_exception(monkeypatch):
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import InMemoryMetricReader
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )
    from app.observability import execution

    reader = InMemoryMetricReader()
    provider = MeterProvider(metric_readers=[reader])
    trace_provider = TracerProvider()
    exporter = InMemorySpanExporter()
    trace_provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(execution, "tracer", trace_provider.get_tracer("test"))
    meter = provider.get_meter("test")
    monkeypatch.setattr(
        telemetry,
        "embedding_calls",
        meter.create_counter("supplychainiq.embedding.calls"),
    )
    monkeypatch.setattr(
        telemetry,
        "embedding_inputs",
        meter.create_counter("supplychainiq.embedding.inputs"),
    )
    monkeypatch.setattr(
        telemetry,
        "embedding_duration",
        meter.create_histogram("supplychainiq.embedding.duration", unit="ms"),
    )
    try:
        with telemetry.observe_embedding("all-MiniLM-L6-v2", "documents", 3):
            pass
        with pytest.raises(RuntimeError):
            with telemetry.observe_embedding("private-model-path", "query", 1):
                raise RuntimeError("private-document-text")
        metrics = {
            metric.name: metric
            for resource in reader.get_metrics_data().resource_metrics
            for scope in resource.scope_metrics
            for metric in scope.metrics
        }
        assert set(metrics) == {
            "supplychainiq.embedding.calls",
            "supplychainiq.embedding.inputs",
            "supplychainiq.embedding.duration",
        }
        assert (
            sum(
                p.value
                for p in metrics["supplychainiq.embedding.calls"].data.data_points
            )
            == 2
        )
        assert (
            sum(
                p.value
                for p in metrics["supplychainiq.embedding.inputs"].data.data_points
            )
            == 3
        )
        spans = exporter.get_finished_spans()
        assert len(spans) == 2
        assert spans[1].status.status_code.name == "ERROR"
        assert spans[1].attributes["embedding.model"] == "other"
        assert not spans[1].events
        assert "private-document-text" not in str(spans[1].attributes)
    finally:
        provider.shutdown()
        trace_provider.shutdown()
