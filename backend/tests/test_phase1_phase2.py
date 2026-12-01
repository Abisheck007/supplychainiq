import math
import pytest
from pydantic import ValidationError

from app.cost.token_tracker import token_tracker
from app.cost.pricing.model_pricing import get_model_pricing
from app.cost.pricing.embedding_pricing import get_embedding_price
from app.cost.pricing.tool_pricing import get_tool_price
from app.cost.calculators.llm_cost import llm_cost_calculator
from app.cost.calculators.workflow_cost import workflow_cost_calculator
from app.cost.calculators.infrastructure_cost import infrastructure_cost_calculator
from app.cost.budget_manager import budget_manager
from app.cost.cost_optimizer import cost_optimizer
from app.schemas.costs import (
    LLMUsageRequest, WorkflowCostRequest, BudgetRequest,
    InfrastructureCostRequest, OptimizeCostRequest,
)
from app.database.mongodb.cost_record import build_cost_record


def test_cached_tokens_included_in_input_and_not_double_billed():
    usage = token_tracker.track(input_tokens=1000, cached_tokens=200, output_tokens=500)
    assert usage["uncached_input_tokens"] == 800
    assert usage["total_tokens"] == 1500
    result = llm_cost_calculator.calculate(
        model_name="gpt-4o-mini", input_tokens=1000,
        cached_tokens=200, output_tokens=500,
    )
    assert result["total_cost"] == pytest.approx(0.000435)
    assert result["input_cost"] == pytest.approx(0.00012)
    assert result["cached_cost"] == pytest.approx(0.000015)


def test_bad_cached_tokens_rejected():
    with pytest.raises(ValidationError):
        LLMUsageRequest(model_name="gpt-4o-mini", input_tokens=1, cached_tokens=2)
    with pytest.raises(ValueError):
        token_tracker.track(input_tokens=1, cached_tokens=2)


@pytest.mark.parametrize("get_price,name", [
    (get_model_pricing, "unknown-model"),
    (get_embedding_price, "unknown-model"),
    (get_tool_price, "unknown-tool"),
])
def test_unknown_prices_rejected(get_price, name):
    with pytest.raises(ValueError):
        get_price(name)


def test_workflow_rollup_and_negative_rejected():
    result = workflow_cost_calculator.calculate(
        components=[{"name": "llm", "type": "llm", "cost": 0.4},
                    {"name": "tool", "type": "tool", "cost": 0.1}]
    )
    assert result["total_cost"] == pytest.approx(0.5)
    assert result["is_rollup"] is True
    with pytest.raises(ValueError):
        workflow_cost_calculator.calculate(
            components=[{"name": "invalid", "type": "tool", "cost": -1}]
        )
    with pytest.raises(ValidationError):
        WorkflowCostRequest(components=[{"name": "invalid", "type": "tool", "cost": -1}])


def test_finite_schemas_and_price_validation():
    with pytest.raises(ValidationError):
        BudgetRequest(budget=float("inf"), estimated_cost=1)
    with pytest.raises(ValidationError):
        InfrastructureCostRequest(compute_seconds=math.nan)
    with pytest.raises(ValidationError):
        OptimizeCostRequest(candidates=[{"model": "demo"}])


def test_budget_is_advisory():
    result = budget_manager.check_budget(estimated_cost=2.5, budget=2.0)
    assert result["decision"] == "BLOCK"
    assert result["remaining"] == pytest.approx(-0.5)


def test_cost_optimizer_validates_candidates():
    with pytest.raises(ValueError):
        cost_optimizer.choose_model(candidates=[{"model": "m"}])
    result = cost_optimizer.choose_model(
        candidates=[{"model": "m1", "estimated_cost": 0.2},
                    {"model": "m2", "estimated_cost": 0.1}],
        max_cost=0.15,
    )
    assert result["model"]["model"] == "m2"


def test_infrastructure_cost():
    result = infrastructure_cost_calculator.calculate(
        compute_seconds=3600, compute_rate_per_hour=0.36,
        storage_gb_hours=2, storage_rate_per_gb_hour=0.02,
    )
    assert result["total_cost"] == pytest.approx(0.4)


def test_cost_record_preserves_nested_data_and_normalized_amount():
    data = {"total_cost": 0.25, "components": []}
    record = build_cost_record(
        user_id="user1", tenant_id="tenant1", trace_id="trace123",
        cost_type="workflow", cost_data=data, amount_usd=0.25,
        workflow_id="wf1", idempotency_key="retry1", request_hash="abc",
    )
    assert record["cost"] == data
    assert record["amount_usd"] == 0.25
    assert record["is_rollup"] is True
    assert record["tenant_id"] == "tenant1"
    with pytest.raises(ValueError):
        build_cost_record(user_id="user1", tenant_id="", trace_id=None,
                          cost_type="llm", cost_data={}, amount_usd=0.1)
