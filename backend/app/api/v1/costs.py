"""SupplyChainIQ cost routes: Phase 1 calculations + Phase 2 secure writes.

Replace your EXISTING FastAPI cost router with this module. If your router is
in a different directory, use its current location; do not register both.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Dict, Tuple

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from app.dependencies import get_current_user
from app.database.mongodb.connection import MongoDB
from app.database.mongodb.cost_record import build_cost_record
from app.cost.token_tracker import token_tracker
from app.cost.calculators.llm_cost import llm_cost_calculator
from app.cost.calculators.workflow_cost import workflow_cost_calculator
from app.cost.calculators.infrastructure_cost import infrastructure_cost_calculator
from app.cost.pricing.embedding_pricing import get_embedding_price, PRICING_VERSION as EMBEDDING_PRICING_VERSION
from app.cost.pricing.tool_pricing import get_tool_price, PRICING_VERSION as TOOL_PRICING_VERSION
from app.cost.money import nonnegative_decimal, usd
from app.cost.budget_manager import budget_manager
from app.cost.cost_optimizer import cost_optimizer
from app.schemas.costs import (
    LLMUsageRequest, ToolUsageRequest, EmbeddingUsageRequest,
    WorkflowCostRequest, InfrastructureCostRequest, BudgetRequest,
    CostRecordRequest, OptimizeCostRequest, CostContext,
)
from app.observability.tracing import get_current_trace_id
from app.observability.metrics import record_cost as record_cost_metric

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/costs", tags=["Cost Analysis"])


def _identity(current_user: Dict[str, Any]) -> Tuple[str, str]:
    tenant_id = current_user.get("tenant_id")
    user_id = (current_user.get("user_id") or current_user.get("id")
               or current_user.get("sub"))
    if not tenant_id:
        raise HTTPException(status_code=403, detail="A tenant is required for cost operations")
    if not user_id:
        raise HTTPException(status_code=401, detail="Unable to identify authenticated user")
    return str(user_id), str(tenant_id)


def _request_hash(cost_type: str, payload: CostContext) -> str:
    # Hash the caller's intended usage, not recalculated prices (which may change).
    value = payload.model_dump(mode="json", exclude_none=True,
                               exclude={"trace_id", "idempotency_key"})
    serialized = json.dumps({"cost_type": cost_type, "payload": value},
                            sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


async def save_cost_record(
    *, current_user: Dict[str, Any], cost_type: str,
    cost_data: Dict[str, Any], amount_usd: float,
    payload: CostContext, model_name: str | None = None,
) -> tuple[Dict[str, Any], bool]:
    """Return (stored_document, was_inserted). Replays never double-insert."""
    user_id, tenant_id = _identity(current_user)
    database = MongoDB.get_database()
    collection = database["cost_records"]
    key = payload.idempotency_key
    digest = _request_hash(cost_type, payload)

    if key:
        existing = await collection.find_one({"tenant_id": tenant_id,
                                              "idempotency_key": key})
        if existing:
            if existing.get("request_hash") != digest:
                raise HTTPException(status_code=409, detail="Idempotency key was reused for a different cost event")
            return existing, False

    # A workflow reference is accepted only if the workflow belongs to this tenant.
    if payload.workflow_id:
        owned_workflow = await database["workflows"].find_one(
            {"tenant_id": tenant_id, "workflow_id": payload.workflow_id},
            {"_id": 1},
        )
        if owned_workflow is None:
            raise HTTPException(status_code=422, detail="Unknown workflow_id for this tenant")

    document = build_cost_record(
        user_id=user_id, tenant_id=tenant_id,
        trace_id=get_current_trace_id(),
        cost_type=cost_type, cost_data=cost_data, amount_usd=amount_usd,
        workflow_id=payload.workflow_id, model_name=model_name,
        idempotency_key=key, request_hash=digest if key else None,
    )
    try:
        result = await collection.insert_one(document)
        document["_id"] = result.inserted_id
    except DuplicateKeyError:
        # Concurrent requests may race. Unique tenant/key index resolves it.
        if not key:
            raise
        existing = await collection.find_one({"tenant_id": tenant_id,
                                              "idempotency_key": key})
        if not existing:
            raise
        if existing.get("request_hash") != digest:
            raise HTTPException(status_code=409, detail="Idempotency key was reused for a different cost event")
        return existing, False

    # Prometheus cost counters reflect successful direct cost writes only.
    # Workflow aggregate records are rollups; emitting another spend metric
    # for them would double count their component costs.
    if cost_type != "workflow":
        try:
            record_cost_metric(cost_type=cost_type,
                               amount=document["amount_usd"],
                               model_name=model_name)
        except Exception:
            logger.exception("Cost saved but telemetry metric emission failed")
    return document, True


def _result(document: Dict[str, Any], created: bool) -> Dict[str, Any]:
    return {"success": True, "record_id": str(document["_id"]),
            "created": created}


@router.post("/llm")
async def calculate_llm_cost(
    payload: LLMUsageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        usage = token_tracker.track(input_tokens=payload.input_tokens,
                                    output_tokens=payload.output_tokens,
                                    cached_tokens=payload.cached_tokens)
        cost = llm_cost_calculator.calculate(
            model_name=payload.model_name,
            input_tokens=payload.input_tokens,
            output_tokens=payload.output_tokens,
            cached_tokens=payload.cached_tokens,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    stored, created = await save_cost_record(
        current_user=current_user, cost_type="llm",
        cost_data={"usage": usage, "cost": cost},
        amount_usd=cost["total_cost"],
        model_name=payload.model_name, payload=payload,
    )
    return {**_result(stored, created), "cost_type": "llm", **stored["cost"]}


@router.post("/tool")
async def calculate_tool_cost(
    payload: ToolUsageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        unit_price = nonnegative_decimal(get_tool_price(payload.tool_name), name="unit_price")
        cost = {
            "tool_name": payload.tool_name,
            "quantity": payload.quantity,
            "unit_price": usd(unit_price),
            "total_cost": usd(unit_price * payload.quantity),
            "currency": "USD", "pricing_version": TOOL_PRICING_VERSION,
            "is_estimate": True,
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    stored, created = await save_cost_record(
        current_user=current_user, cost_type="tool", cost_data=cost,
        amount_usd=cost["total_cost"], payload=payload,
    )
    return {**_result(stored, created), "cost_type": "tool", "cost": stored["cost"]}


@router.post("/embedding")
async def calculate_embedding_cost(
    payload: EmbeddingUsageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        rate = nonnegative_decimal(get_embedding_price(payload.model_name), name="price_per_1k")
        cost = {
            "model_name": payload.model_name,
            "tokens": payload.tokens,
            "price_per_1k": usd(rate),
            "total_cost": usd((nonnegative_decimal(payload.tokens) / 1000) * rate),
            "currency": "USD", "pricing_version": EMBEDDING_PRICING_VERSION,
            "is_estimate": True,
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    stored, created = await save_cost_record(
        current_user=current_user, cost_type="embedding", cost_data=cost,
        amount_usd=cost["total_cost"], model_name=payload.model_name,
        payload=payload,
    )
    return {**_result(stored, created), "cost_type": "embedding", "cost": stored["cost"]}


@router.post("/workflow")
async def calculate_workflow_cost(
    payload: WorkflowCostRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        cost = workflow_cost_calculator.calculate(
            components=[component.model_dump() for component in payload.components],
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    stored, created = await save_cost_record(
        current_user=current_user, cost_type="workflow", cost_data=cost,
        amount_usd=cost["total_cost"], payload=payload,
    )
    return {**_result(stored, created), "cost_type": "workflow", **stored["cost"]}


@router.post("/infrastructure")
async def calculate_infrastructure_cost(
    payload: InfrastructureCostRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    try:
        cost = infrastructure_cost_calculator.calculate(
            compute_seconds=payload.compute_seconds,
            compute_rate_per_hour=payload.compute_rate_per_hour,
            storage_gb_hours=payload.storage_gb_hours,
            storage_rate_per_gb_hour=payload.storage_rate_per_gb_hour,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    stored, created = await save_cost_record(
        current_user=current_user, cost_type="infrastructure", cost_data=cost,
        amount_usd=cost["total_cost"], payload=payload,
    )
    return {**_result(stored, created), "cost_type": "infrastructure", **stored["cost"]}


@router.post("/budget/check")
async def check_budget(
    payload: BudgetRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    _identity(current_user)
    try:
        result = budget_manager.check_budget(
            estimated_cost=payload.estimated_cost, budget=payload.budget,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"success": True, **result}


@router.post("/optimize")
async def optimize_model_cost(
    payload: OptimizeCostRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    _identity(current_user)
    try:
        result = cost_optimizer.choose_model(
            candidates=[candidate.model_dump(exclude_none=True) for candidate in payload.candidates],
            max_cost=payload.max_cost,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"success": True, **result}


@router.post("/record")
async def record_cost(
    payload: CostRecordRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    # Generic records are estimates supplied by the caller, NOT verified invoices.
    raw_amount = payload.cost_data.get("amount_usd", payload.cost_data.get("total_cost"))
    try:
        amount = usd(nonnegative_decimal(raw_amount, name="amount_usd/total_cost"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    stored, created = await save_cost_record(
        current_user=current_user, cost_type=payload.cost_type,
        cost_data=payload.cost_data, amount_usd=amount,
        model_name=payload.cost_data.get("model_name"), payload=payload,
    )
    return _result(stored, created)


@router.get("/{record_id}")
async def get_cost_record(
    record_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    _, tenant_id = _identity(current_user)
    if not ObjectId.is_valid(record_id):
        raise HTTPException(status_code=422, detail="Invalid cost record ID")
    database = MongoDB.get_database()
    document = await database["cost_records"].find_one({
        "_id": ObjectId(record_id), "tenant_id": tenant_id,
    })
    if document is None:
        raise HTTPException(status_code=404, detail="Cost record not found")
    document["_id"] = str(document["_id"])
    return {"success": True, "record": document}
