"""Batch B1 regression tests. No real database writes or purchase orders."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.observability import execution, metrics
from app.workflows import workflow_service as service_module
from app.workflows import workflow_engine as engine_module

USER = {"tenant_id": "tenant-a", "user_id": "operator", "role": "admin"}
REQUEST = {
    "product_id": "P1001",
    "supplier_id": "SUP1001",
    "quantity": 10,
    "amount": 500.0,
}
PROPOSAL = {
    **REQUEST,
    "unit_price": 500.0,
    "total_amount": 5000.0,
    "pricing_version": 2,
}


@pytest.mark.asyncio
@pytest.mark.parametrize("success", [True, False])
async def test_agent_counts_once_and_preserves_result(monkeypatch, success):
    record = Mock()
    monkeypatch.setattr(execution, "record_agent_execution", record)
    result = SimpleNamespace(success=success)
    agent = SimpleNamespace(name="inventory_agent", run=AsyncMock(return_value=result))
    context = object()
    assert (
        await execution.run_instrumented_agent(
            agent, task="private input", context=context, source="copilot"
        )
        is result
    )
    record.assert_called_once_with(agent_name="inventory_agent")
    agent.run.assert_awaited_once_with(task="private input", context=context)


@pytest.mark.asyncio
async def test_raised_agent_failure_counted_once(monkeypatch):
    record = Mock()
    monkeypatch.setattr(execution, "record_agent_execution", record)
    agent = SimpleNamespace(
        name="inventory_agent", run=AsyncMock(side_effect=RuntimeError("test"))
    )
    with pytest.raises(RuntimeError):
        await execution.run_instrumented_agent(
            agent, task="test", context=None, source="workflow"
        )
    record.assert_called_once_with(agent_name="inventory_agent")


@pytest.mark.asyncio
async def test_metric_error_does_not_block_agent(monkeypatch):
    monkeypatch.setattr(
        execution, "record_agent_execution", Mock(side_effect=RuntimeError)
    )
    agent = SimpleNamespace(
        name="inventory_agent",
        run=AsyncMock(return_value=SimpleNamespace(success=True)),
    )
    assert (
        await execution.run_instrumented_agent(
            agent, task="test", context=None, source="agent_api"
        )
    ).success


@pytest.mark.asyncio
async def test_terminal_compare_and_set_records_once(monkeypatch):
    previous = {
        "workflow_name": "purchase_replenishment",
        "created_at": datetime.now(timezone.utc) - timedelta(seconds=10),
    }
    collection = SimpleNamespace(
        find_one_and_update=AsyncMock(side_effect=[previous, None])
    )
    monkeypatch.setattr(service_module.Collections, "workflows", lambda: collection)
    record = Mock()
    monkeypatch.setattr(service_module, "record_workflow_success", record)
    service = service_module.WorkflowService()
    args = dict(
        expected_statuses=("approved", "waiting_for_approval"),
        updates={"status": "completed"},
    )
    assert await service.transition_terminal("w1", "tenant-a", **args)
    assert not await service.transition_terminal("w1", "tenant-a", **args)
    assert record.call_count == 1
    assert record.call_args.kwargs["duration_ms"] >= 10000
    assert collection.find_one_and_update.call_args.args[0] == {
        "workflow_id": "w1",
        "tenant_id": "tenant-a",
        "status": {"$in": ["approved", "waiting_for_approval"]},
    }


@pytest.mark.asyncio
async def test_terminal_failure_missing_timestamp(monkeypatch):
    collection = SimpleNamespace(
        find_one_and_update=AsyncMock(
            return_value={"workflow_name": "purchase_replenishment"}
        )
    )
    monkeypatch.setattr(service_module.Collections, "workflows", lambda: collection)
    record = Mock()
    monkeypatch.setattr(service_module, "record_workflow_failure", record)
    assert await service_module.WorkflowService.transition_terminal(
        "w", "tenant-a", expected_statuses=("running",), updates={"status": "failed"}
    )
    record.assert_called_once_with(
        workflow_name="purchase_replenishment", duration_ms=None
    )


@pytest.mark.asyncio
async def test_invalid_terminal_transition_refused(monkeypatch):
    collection = Mock()
    monkeypatch.setattr(service_module.Collections, "workflows", lambda: collection)
    with pytest.raises(ValueError):
        await service_module.WorkflowService.transition_terminal(
            "w",
            "tenant-a",
            expected_statuses=("completed",),
            updates={"status": "failed"},
        )
    collection.find_one_and_update.assert_not_called()


def test_unknown_latency_not_recorded(monkeypatch):
    counter, histogram = Mock(), Mock()
    monkeypatch.setattr(metrics, "workflow_counter", counter)
    monkeypatch.setattr(metrics, "workflow_duration", histogram)
    metrics.record_workflow_success("purchase_replenishment", None)
    counter.add.assert_called_once()
    histogram.record.assert_not_called()


@pytest.fixture
def engine_dependencies(monkeypatch):
    service = SimpleNamespace(
        create=AsyncMock(),
        update=AsyncMock(return_value=True),
        transition_terminal=AsyncMock(return_value=True),
        get=AsyncMock(),
    )
    approval = SimpleNamespace(
        create_request=AsyncMock(return_value="a1"), get_approved_request=AsyncMock()
    )
    tool = SimpleNamespace(
        execute=AsyncMock(
            return_value={"success": True, "result": {"purchase_order_id": "po1"}}
        )
    )
    monkeypatch.setattr(engine_module, "workflow_service", service)
    monkeypatch.setattr(engine_module, "approval_service", approval)
    monkeypatch.setattr(engine_module, "tool_executor", tool)
    monkeypatch.setattr(
        engine_module.workflow_registry,
        "get",
        lambda _: {"name": "purchase_replenishment"},
    )
    return service, approval, tool


@pytest.mark.asyncio
async def test_waiting_for_approval_is_not_terminal(monkeypatch, engine_dependencies):
    service, approval, tool = engine_dependencies
    engine = engine_module.WorkflowEngine()
    run = AsyncMock(
        side_effect=[
            SimpleNamespace(result={"found": True}),
            SimpleNamespace(result={"found": True}),
            SimpleNamespace(result=PROPOSAL),
        ]
    )
    monkeypatch.setattr(engine, "_run_agent", run)
    result = await engine.execute_purchase_replenishment(payload=REQUEST, user=USER)
    assert result["status"] == "waiting_for_approval"
    service.transition_terminal.assert_not_awaited()
    tool.execute.assert_not_awaited()
    approval.create_request.assert_awaited_once()
    assert service.update.call_args.kwargs["expected_status"] == "running"


@pytest.mark.asyncio
async def test_initial_failure_is_terminal(monkeypatch, engine_dependencies):
    service, _, tool = engine_dependencies
    engine = engine_module.WorkflowEngine()
    monkeypatch.setattr(
        engine,
        "_run_agent",
        AsyncMock(return_value=SimpleNamespace(result={"found": False})),
    )
    with pytest.raises(engine_module.WorkflowExecutionError):
        await engine.execute_purchase_replenishment(payload=REQUEST, user=USER)
    assert service.transition_terminal.call_args.kwargs["updates"]["status"] == "failed"
    tool.execute.assert_not_awaited()


def setup_resume(service, approval):
    service.get.return_value = {
        "status": "approved",
        "approval_id": "a1",
        "purchase_order": PROPOSAL,
    }
    approval.get_approved_request.return_value = {
        "action": "create_purchase_order",
        "resource": "purchase_order",
        "payload": {**PROPOSAL, "workflow_id": "w1"},
    }


@pytest.mark.asyncio
async def test_resume_records_only_after_tool_success(engine_dependencies):
    service, approval, tool = engine_dependencies
    setup_resume(service, approval)
    result = (
        await engine_module.WorkflowEngine().resume_approved_purchase_replenishment(
            workflow_id="w1", user=USER
        )
    )
    assert result["status"] == "completed"
    assert (
        service.transition_terminal.call_args.kwargs["updates"]["status"] == "completed"
    )
    assert (
        tool.execute.call_args.kwargs["idempotency_key"]
        == "workflow:w1:create_purchase_order"
    )
    assert tool.execute.call_args.kwargs["arguments"] == {**REQUEST, "amount": 5000.0}


@pytest.mark.asyncio
async def test_retryable_resume_failure_not_terminal(engine_dependencies):
    service, approval, tool = engine_dependencies
    setup_resume(service, approval)
    tool.execute.side_effect = TimeoutError()
    with pytest.raises(engine_module.WorkflowExecutionError):
        await engine_module.WorkflowEngine().resume_approved_purchase_replenishment(
            workflow_id="w1", user=USER
        )
    service.transition_terminal.assert_not_awaited()


@pytest.mark.asyncio
async def test_completed_replay_not_counted(engine_dependencies):
    service, approval, tool = engine_dependencies
    service.get.return_value = {
        "status": "completed",
        "purchase_order": {"purchase_order_id": "po1"},
    }
    result = (
        await engine_module.WorkflowEngine().resume_approved_purchase_replenishment(
            workflow_id="w1", user=USER
        )
    )
    assert result["idempotent_replay"] is True
    service.transition_terminal.assert_not_awaited()
    approval.get_approved_request.assert_not_awaited()
    tool.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_concurrent_completion_loser_returns_stored_result(engine_dependencies):
    service, approval, tool = engine_dependencies
    setup_resume(service, approval)
    service.get.side_effect = [
        service.get.return_value,
        {"status": "completed", "purchase_order": {"purchase_order_id": "po1"}},
    ]
    service.transition_terminal.return_value = False
    result = (
        await engine_module.WorkflowEngine().resume_approved_purchase_replenishment(
            workflow_id="w1", user=USER
        )
    )
    assert result["idempotent_replay"] is True
    assert result["purchase_order"]["purchase_order_id"] == "po1"


@pytest.mark.asyncio
async def test_resume_without_approval_does_not_execute(engine_dependencies):
    service, approval, tool = engine_dependencies
    setup_resume(service, approval)
    approval.get_approved_request.return_value = None
    with pytest.raises(ValueError):
        await engine_module.WorkflowEngine().resume_approved_purchase_replenishment(
            workflow_id="w1", user=USER
        )
    service.transition_terminal.assert_not_awaited()
    tool.execute.assert_not_awaited()


@pytest.mark.asyncio
async def test_agent_span_marks_returned_failure_without_task_payload(monkeypatch):
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )
    from opentelemetry.trace import StatusCode

    provider = TracerProvider()
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(execution, "tracer", provider.get_tracer("batch-b-test"))
    monkeypatch.setattr(execution, "record_agent_execution", Mock())
    agent = SimpleNamespace(
        name="inventory_agent",
        run=AsyncMock(return_value=SimpleNamespace(success=False)),
    )
    try:
        await execution.run_instrumented_agent(
            agent, task="sensitive-task", context=None, source="workflow"
        )
        (recorded,) = exporter.get_finished_spans()
        assert recorded.status.status_code == StatusCode.ERROR
        assert recorded.attributes["agent.success"] is False
        assert "sensitive-task" not in str(recorded.attributes)
        assert not recorded.events
    finally:
        provider.shutdown()


@pytest.mark.asyncio
@pytest.mark.parametrize("legacy", [True, False])
async def test_resume_rejects_legacy_or_changed_total(engine_dependencies, legacy):
    service, approval, tool = engine_dependencies
    setup_resume(service, approval)
    payload = approval.get_approved_request.return_value["payload"]
    if legacy:
        payload.pop("pricing_version")
    else:
        payload["total_amount"] = 500.0
    with pytest.raises(engine_module.WorkflowExecutionError):
        await engine_module.WorkflowEngine().resume_approved_purchase_replenishment(
            workflow_id="w1", user=USER
        )
    tool.execute.assert_not_awaited()
    service.transition_terminal.assert_not_awaited()
