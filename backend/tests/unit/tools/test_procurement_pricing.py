import pytest
from app.schemas.procurement_pricing import calculate_total, approved_order_arguments
from app.schemas.workflows import PurchaseReplenishmentRequest
from pydantic import ValidationError


@pytest.mark.parametrize(
    "quantity,price,total",
    [(10, 500, 5000), (3, 0.10, 0.30), (1, 100000, 100000), (100, 20000, 2000000)],
)
def test_exact_order_total(quantity, price, total):
    assert calculate_total(quantity, price) == total


@pytest.mark.parametrize(
    "quantity,price",
    [
        (True, 5),
        (1.5, 5),
        (0, 5),
        (1, True),
        (1, float("nan")),
        (1, float("inf")),
        (1, 0.001),
        (3, 1e308),
    ],
)
def test_invalid_workflow_pricing(quantity, price):
    with pytest.raises(ValueError):
        calculate_total(quantity, price)


@pytest.mark.parametrize(
    "change",
    [
        {"pricing_version": 1},
        {"total_amount": 500},
        {"unit_price": 100},
        {"amount": 100},
        {"quantity": 1},
    ],
)
def test_invalid_proposal(change):
    proposal = {
        "product_id": "P1001",
        "supplier_id": "SUP-1001",
        "quantity": 10,
        "amount": 500,
        "unit_price": 500,
        "total_amount": 5000,
        "pricing_version": 2,
    }
    with pytest.raises(ValueError):
        approved_order_arguments({**proposal, **change})


def test_proposal_to_tool():
    proposal = {
        "product_id": "P1001",
        "supplier_id": "SUP-1001",
        "quantity": 10,
        "amount": 500,
        "unit_price": 500,
        "total_amount": 5000,
        "pricing_version": 2,
    }
    assert approved_order_arguments(proposal) == {
        "product_id": "P1001",
        "supplier_id": "SUP-1001",
        "quantity": 10,
        "amount": 5000,
    }


def test_workflow_schema_rejects_subcent_price():
    with pytest.raises(ValidationError):
        PurchaseReplenishmentRequest(
            product_id="P1001", supplier_id="SUP-1001", quantity=1, amount=0.001
        )


@pytest.mark.asyncio
async def test_real_procurement_agent_returns_explicit_price_and_total():
    from app.agents.procurement.agent import ProcurementAgent
    from app.agents.base.agent_context import AgentContext

    ctx = AgentContext(
        user={"tenant_id": "tenant-a", "user_id": "u1", "role": "admin"},
        arguments={
            "product_id": "P1001",
            "supplier_id": "SUP-1001",
            "quantity": 10,
            "amount": 500.0,
        },
    )
    result = await ProcurementAgent().run(task="Prepare proposal", context=ctx)
    assert result.success
    assert result.result["amount"] == result.result["unit_price"] == 500
    assert result.result["total_amount"] == 5000
    assert approved_order_arguments(result.result)["amount"] == 5000


@pytest.mark.parametrize(
    "total,action",
    [
        (100000, "allow"),
        (100000.01, "escalate"),
        (1000000, "escalate"),
        (1000000.01, "escalate"),
        (5000000, "escalate"),
        (5000000.01, "block"),
    ],
)
def test_thresholds_use_the_order_total(total, action):
    from app.guardrails.policies.business_rules import BusinessRules

    for quantity in (1, 10, 100):
        result = BusinessRules.evaluate(
            "create_purchase_order", {"amount": total, "quantity": quantity}
        )
        assert result.action == action
        assert float(result.metadata["total_amount"]) == total


@pytest.mark.asyncio
async def test_service_persists_normalized_order_total(monkeypatch):
    from unittest.mock import AsyncMock, Mock
    from app.services import purchase_order_service as module

    orders = Mock()
    orders.insert_one = AsyncMock(return_value=Mock(inserted_id="test-id"))
    monkeypatch.setattr(
        module.MongoDB,
        "get_database",
        lambda: {
            "purchase_orders": orders,
            "suppliers": Mock(find_one=AsyncMock(return_value={})),
            "inventory": Mock(find_one=AsyncMock(return_value={})),
        },
    )
    monkeypatch.setattr(module, "require_tenant_idempotency_index", AsyncMock())
    proposal = {
        "product_id": "P1001",
        "supplier_id": "SUP-1001",
        "quantity": 10,
        "amount": 500,
        "unit_price": 500,
        "total_amount": 5000,
        "pricing_version": 2,
    }
    result = await module.PurchaseOrderService.create_purchase_order(
        tenant_id="tenant-a",
        idempotency_key="test-key",
        **approved_order_arguments(proposal)
    )
    assert orders.insert_one.call_args.args[0]["amount"] == 5000
    assert result["amount"] == 5000
