"""Regression coverage for the real registry executor, with mocked persistence."""

from unittest.mock import AsyncMock, Mock

import pytest

from app.guardrails.tool.tool_guardrail import run_tool_guardrail
from app.guardrails.tool import verified_approval as approval_module
from app.guardrails.policies.business_rules import BusinessRules
from app.tools.registry import tool_executor as executor_module
from app.tools.registry.tool_executor import ToolExecutor, ToolPermissionDeniedError
from app.tools.registry.tool_registry import tool_registry
from app.tools.inventory.tools import register_inventory_tools, inventory_service
from app.tools.supplier.tools import register_supplier_tools
from app.tools.procurement.tools import register_procurement_tools
from app.services.inventory_service import InventoryService, MongoDB
from app.services.copilot_service import CopilotService
from app.reliability.idempotency import IdempotencyStore
from app.reliability.unique_index import require_tenant_idempotency_index
from app.tools.executor import ToolExecutor as LegacyExecutor

USER = {"user_id": "u1", "tenant_id": "tenant-a", "role": "admin"}
ARGS = {
    "supplier_id": "SUP1",
    "product_id": "P1001",
    "quantity": 100,
    "amount": 2000000.0,
}
KEY = "workflow:w1:create_purchase_order"


@pytest.fixture(autouse=True)
def registered_tools(monkeypatch):
    # Preserve other test registrations.
    monkeypatch.setattr(tool_registry, "_tools", {})
    register_inventory_tools()
    register_supplier_tools()
    register_procurement_tools()


@pytest.mark.asyncio
async def test_get_inventory(monkeypatch):
    get = AsyncMock(return_value={"product_id": "P1001", "quantity": 250})
    monkeypatch.setattr(inventory_service, "get_inventory", get)
    metric = Mock()
    monkeypatch.setattr(executor_module, "record_tool_execution", metric)
    result = await ToolExecutor().execute(
        "get_inventory", {"product_id": "P1001"}, user=USER
    )
    assert result["success"] is True
    assert result["result"]["quantity"] == 250
    get.assert_awaited_once_with(product_id="P1001", tenant_id="tenant-a")
    assert metric.call_count == 1
    assert metric.call_args.kwargs["duration_ms"] >= 0


@pytest.mark.asyncio
async def test_missing_tenant_and_spoofing(monkeypatch):
    get = AsyncMock()
    monkeypatch.setattr(inventory_service, "get_inventory", get)
    with pytest.raises(ToolPermissionDeniedError):
        await ToolExecutor().execute(
            "get_inventory", {"product_id": "P1001"}, role="admin"
        )
    with pytest.raises(ToolPermissionDeniedError):
        await ToolExecutor().execute(
            "get_inventory", {"product_id": "P1001"}, user={**USER, "tenant_id": ""}
        )
    with pytest.raises(ToolPermissionDeniedError):
        await ToolExecutor().execute(
            "get_inventory", {"product_id": "P1001", "tenant_id": "tenant-b"}, user=USER
        )
    get.assert_not_awaited()


@pytest.mark.asyncio
async def test_service_query_is_tenant_scoped(monkeypatch):
    collection = Mock()
    collection.find_one = AsyncMock(return_value=None)
    monkeypatch.setattr(MongoDB, "get_database", lambda: {"inventory": collection})
    service = InventoryService()
    assert await service.get_inventory("P1001", "tenant-a") is None
    collection.find_one.assert_awaited_once_with(
        {"product_id": "P1001", "tenant_id": "tenant-a"}, {"_id": 0}
    )
    with pytest.raises(ValueError):
        await service.get_inventory("P1001", "")


@pytest.mark.asyncio
async def test_name_caller_and_role_denial():
    decision, _ = await run_tool_guardrail(
        tool_name="get_inventory", arguments={"product_id": "P1001"}, user=USER
    )
    assert decision is True
    decision, _ = await run_tool_guardrail(
        tool_name="get_inventory",
        arguments={"product_id": "P1001"},
        user={**USER, "role": "analyst"},
    )
    assert decision is False
    decision, _ = await run_tool_guardrail(tool_name="missing", user=USER)
    assert decision is False


@pytest.mark.parametrize(
    "changes",
    [
        {"quantity": True},
        {"quantity": 1.5},
        {"amount": float("nan")},
        {"amount": float("inf")},
        {"amount": True},
    ],
)
@pytest.mark.asyncio
async def test_bad_procurement_arguments(changes):
    decision, _ = await run_tool_guardrail(
        tool_name="create_purchase_order", arguments={**ARGS, **changes}, user=USER
    )
    assert decision is False


@pytest.mark.asyncio
async def test_total_amount_not_multiplied_twice():
    decision, _ = await run_tool_guardrail(
        tool_name="create_purchase_order", arguments=ARGS, user=USER
    )
    assert decision == "approval_required"
    assert (
        BusinessRules.evaluate(
            "create_purchase_order", {**ARGS, "quantity": 251}
        ).action
        == "escalate"
    )
    assert (
        BusinessRules.evaluate(
            "create_purchase_order", {**ARGS, "amount": 5000001}
        ).action
        == "block"
    )
    assert (
        BusinessRules.evaluate(
            "create_purchase_order", {**ARGS, "amount": 100000}
        ).action
        == "allow"
    )


@pytest.fixture
def approval(monkeypatch):
    proposal = {
        **ARGS,
        "amount": 20000.0,
        "unit_price": 20000.0,
        "total_amount": ARGS["amount"],
        "pricing_version": 2,
    }
    record = {
        "_id": "approval1",
        "tenant_id": "tenant-a",
        "status": "approved",
        "action": "create_purchase_order",
        "resource": "purchase_order",
        "required_role": "admin",
        "approved_by": "approver",
        "approved_by_role": "admin",
        "approved_at": "date",
        "payload": {**proposal, "workflow_id": "w1"},
    }
    workflow = {
        "tenant_id": "tenant-a",
        "workflow_id": "w1",
        "workflow_name": "purchase_replenishment",
        "approval_id": "approval1",
        "status": "approved",
        "purchase_order": proposal.copy(),
    }
    monkeypatch.setattr(
        approval_module.approval_service,
        "get_approved_request",
        AsyncMock(return_value=record),
    )
    monkeypatch.setattr(
        approval_module.workflow_service, "get", AsyncMock(return_value=workflow)
    )
    return record, workflow


@pytest.mark.asyncio
async def test_approval_is_refetched_and_linked(approval):
    decision, _ = await run_tool_guardrail(
        tool_name="create_purchase_order",
        arguments=ARGS,
        user=USER,
        verified_approval={"_id": "approval1"},
        idempotency_key=KEY,
    )
    assert decision is True
    approval_module.approval_service.get_approved_request.assert_awaited_once_with(
        approval_id="approval1", tenant_id="tenant-a"
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("tenant_id", "tenant-b"),
        ("status", "pending"),
        ("action", "other"),
        ("resource", "other"),
        ("approved_by_role", "analyst"),
    ],
)
@pytest.mark.asyncio
async def test_invalid_authoritative_approval(approval, field, value):
    approval[0][field] = value
    decision, _ = await run_tool_guardrail(
        tool_name="create_purchase_order",
        arguments=ARGS,
        user=USER,
        verified_approval={"_id": "approval1", "status": "approved"},
        idempotency_key=KEY,
    )
    assert decision is False


@pytest.mark.asyncio
async def test_approval_cannot_replay_with_other_key_or_payload(approval):
    for args, key, evidence in [
        (ARGS, "different", {"_id": "approval1"}),
        ({**ARGS, "quantity": 99}, KEY, {"_id": "approval1"}),
        (ARGS, KEY, None),
    ]:
        decision, _ = await run_tool_guardrail(
            tool_name="create_purchase_order",
            arguments=args,
            user=USER,
            verified_approval=evidence,
            idempotency_key=key,
        )
        assert decision is False


@pytest.mark.asyncio
async def test_legacy_executor_uses_same_tenant_guard(monkeypatch):
    get = AsyncMock(return_value={"product_id": "P1001", "quantity": 9})
    monkeypatch.setattr(inventory_service, "get_inventory", get)
    result = await LegacyExecutor().execute(
        "get_inventory", {"product_id": "P1001"}, USER
    )
    assert result.success and result.data["quantity"] == 9 and result.results
    get.assert_awaited_once_with(product_id="P1001", tenant_id="tenant-a")


@pytest.mark.asyncio
async def test_copilot_read_only_end_to_end(monkeypatch):
    get = AsyncMock(return_value={"product_id": "P1001", "quantity": 250})
    monkeypatch.setattr(inventory_service, "get_inventory", get)
    result = await CopilotService().process_message(
        message="Check availability of product P1001", user=USER
    )
    assert result["success"] is True
    assert result["agent_name"] == "inventory_agent"


@pytest.mark.asyncio
async def test_fail_cannot_overwrite_completed_record(monkeypatch):
    collection = Mock()
    collection.update_one = AsyncMock(return_value=Mock(modified_count=0))
    monkeypatch.setattr(
        MongoDB, "get_database", lambda: {"idempotency_records": collection}
    )
    assert not await IdempotencyStore.fail(
        tenant_id="tenant-a", idempotency_key="x", error="test"
    )
    assert collection.update_one.call_args.args[0]["status"] == "processing"


@pytest.mark.asyncio
async def test_mutation_index_required():
    collection = Mock()
    collection.index_information = AsyncMock(
        return_value={"_id_": {"key": [("_id", 1)]}}
    )
    with pytest.raises(RuntimeError):
        await require_tenant_idempotency_index(collection)
    collection.index_information.return_value = {
        "unique_key": {
            "key": [("tenant_id", 1), ("idempotency_key", 1)],
            "unique": True,
        }
    }
    await require_tenant_idempotency_index(collection)


@pytest.mark.asyncio
async def test_approved_mutation_executes_once_with_stable_key(monkeypatch, approval):
    from app.tools.registry.tool_executor import ToolApprovalRequiredError

    registered = tool_registry.get("create_purchase_order")
    handler = AsyncMock(return_value={"purchase_order_id": "PO-test"})
    monkeypatch.setattr(registered, "function", handler)
    create = AsyncMock(return_value={"status": "processing", "is_new": True})
    complete = AsyncMock(return_value=True)
    monkeypatch.setattr(executor_module.idempotency_store, "create_record", create)
    monkeypatch.setattr(executor_module.idempotency_store, "complete", complete)
    executor = ToolExecutor()
    with pytest.raises(ToolApprovalRequiredError):
        await executor.execute(
            "create_purchase_order", ARGS, user=USER, idempotency_key="test"
        )
    handler.assert_not_awaited()
    create.assert_not_awaited()
    result = await executor.execute(
        "create_purchase_order",
        ARGS,
        user=USER,
        idempotency_key=KEY,
        verified_approval={"_id": "approval1"},
    )
    assert result["success"]
    handler.assert_awaited_once_with(**ARGS, tenant_id="tenant-a", idempotency_key=KEY)
    complete.assert_awaited_once()
    create.return_value = {
        "status": "completed",
        "is_new": False,
        "response": result["result"],
    }
    replay = await executor.execute(
        "create_purchase_order",
        ARGS,
        user=USER,
        idempotency_key=KEY,
        verified_approval={"_id": "approval1"},
    )
    assert replay["idempotent_replay"]
    assert handler.await_count == 1


@pytest.mark.asyncio
async def test_mutation_does_not_retry_on_timeout(monkeypatch, approval):
    from app.tools.registry.tool_executor import ToolExecutionError

    registered = tool_registry.get("create_purchase_order")
    handler = AsyncMock(side_effect=TimeoutError("test"))
    monkeypatch.setattr(registered, "function", handler)
    monkeypatch.setattr(
        executor_module.idempotency_store,
        "create_record",
        AsyncMock(return_value={"status": "processing", "is_new": True}),
    )
    monkeypatch.setattr(
        executor_module.idempotency_store, "fail", AsyncMock(return_value=True)
    )
    with pytest.raises(ToolExecutionError):
        await ToolExecutor().execute(
            "create_purchase_order",
            ARGS,
            user=USER,
            idempotency_key=KEY,
            verified_approval={"_id": "approval1"},
        )
    assert handler.await_count == 1


@pytest.mark.asyncio
async def test_failed_claim_cannot_change_other_record(monkeypatch, approval):
    from app.tools.registry.tool_executor import ToolExecutionError

    monkeypatch.setattr(
        executor_module.idempotency_store,
        "create_record",
        AsyncMock(side_effect=RuntimeError("storage error")),
    )
    fail = AsyncMock()
    monkeypatch.setattr(executor_module.idempotency_store, "fail", fail)
    with pytest.raises(ToolExecutionError):
        await ToolExecutor().execute(
            "create_purchase_order",
            ARGS,
            user=USER,
            idempotency_key=KEY,
            verified_approval={"_id": "approval1"},
        )
    fail.assert_not_awaited()


@pytest.mark.asyncio
async def test_purchase_service_requires_unique_index(monkeypatch):
    from app.services.purchase_order_service import PurchaseOrderService

    collection = Mock()
    collection.index_information = AsyncMock(return_value={})
    collection.insert_one = AsyncMock()
    monkeypatch.setattr(
        MongoDB, "get_database", lambda: {"purchase_orders": collection}
    )
    with pytest.raises(RuntimeError, match="index"):
        await PurchaseOrderService.create_purchase_order(
            **ARGS, tenant_id="tenant-a", idempotency_key="test"
        )
    collection.insert_one.assert_not_awaited()


def test_schemas_reject_nonfinite_and_coerced_amounts():
    from pydantic import ValidationError
    from app.schemas.workflows import PurchaseReplenishmentRequest
    from app.schemas.procurement import PurchaseOrderCreateRequest

    for schema in (PurchaseReplenishmentRequest, PurchaseOrderCreateRequest):
        for changes in ({"amount": True}, {"amount": float("inf")}, {"quantity": 1.5}):
            with pytest.raises(ValidationError):
                schema(**{**ARGS, **changes})


@pytest.mark.asyncio
async def test_direct_procurement_cannot_bypass_guardrail(monkeypatch):
    from fastapi import HTTPException
    from app.api.v1.procurement import create_purchase_order
    from app.schemas.procurement import PurchaseOrderCreateRequest
    from app.services.purchase_order_service import PurchaseOrderService

    service = AsyncMock(return_value={"purchase_order_id": "PO-test"})
    monkeypatch.setattr(PurchaseOrderService, "create_purchase_order", service)
    for args, key, user, expected in [
        (ARGS, "direct", USER, 409),
        ({**ARGS, "quantity": 1}, "direct", {**USER, "role": "analyst"}, 403),
        ({**ARGS, "quantity": 1}, KEY, USER, 403),
        ({**ARGS, "amount": 5000001}, "direct", USER, 403),
    ]:
        with pytest.raises(HTTPException) as err:
            await create_purchase_order(PurchaseOrderCreateRequest(**args), key, user)
        assert err.value.status_code == expected
    service.assert_not_awaited()
    result = await create_purchase_order(
        PurchaseOrderCreateRequest(**{**ARGS, "quantity": 10, "amount": 500.0}),
        "direct",
        USER,
    )
    assert result["purchase_order_id"] == "PO-test"
    service.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("pricing_version", None),
        ("total_amount", 20000),
        ("unit_price", 1),
        ("amount", 1),
    ],
)
async def test_approval_rejects_legacy_or_inconsistent_prices(approval, field, value):
    approval[0]["payload"][field] = value
    decision, _ = await run_tool_guardrail(
        tool_name="create_purchase_order",
        arguments=ARGS,
        user=USER,
        verified_approval={"_id": "approval1"},
        idempotency_key=KEY,
    )
    assert decision is False
