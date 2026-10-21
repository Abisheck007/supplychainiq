from typing import Any, Dict

from bson import ObjectId

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from app.dependencies import get_current_user
from app.database.mongodb.connection import MongoDB

from app.cost.token_tracker import (
    token_tracker,
)

from app.cost.calculators.llm_cost import (
    llm_cost_calculator,
)

from app.cost.calculators.workflow_cost import (
    workflow_cost_calculator,
)

from app.cost.calculators.infrastructure_cost import (
    infrastructure_cost_calculator,
)

from app.cost.pricing.embedding_pricing import (
    get_embedding_price,
)

from app.cost.pricing.tool_pricing import (
    get_tool_price,
)

from app.cost.budget_manager import (
    budget_manager,
)

from app.cost.cost_optimizer import (
    cost_optimizer,
)

from app.database.mongodb.cost_record import (
    build_cost_record,
)

from app.schemas.costs import (
    LLMUsageRequest,
    ToolUsageRequest,
    EmbeddingUsageRequest,
    WorkflowCostRequest,
    InfrastructureCostRequest,
    BudgetRequest,
    CostRecordRequest,
)

from app.observability.tracing import (
    get_current_trace_id,
)

router = APIRouter(
    prefix="/costs",
    tags=["Cost Analysis"],
)


async def save_cost_record(
    *,
    current_user: Dict[str, Any],
    cost_type: str,
    cost_data: Dict[str, Any],
    trace_id: str | None,
) -> str:

    user_id = str(
        current_user.get(
            "user_id",
            current_user.get(
                "id",
                "unknown",
            ),
        )
    )

    tenant_id = current_user.get("tenant_id")

    database = MongoDB.get_database()

    document = build_cost_record(
        user_id=user_id,
        tenant_id=tenant_id,
        trace_id=trace_id,
        cost_type=cost_type,
        cost_data=cost_data,
    )

    result = await database["cost_records"].insert_one(document)

    return str(result.inserted_id)


# =========================================================
# LLM COST
# =========================================================


@router.post("/llm")
async def calculate_llm_cost(
    payload: LLMUsageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    usage = token_tracker.track(
        input_tokens=payload.input_tokens,
        output_tokens=payload.output_tokens,
        cached_tokens=payload.cached_tokens,
    )

    cost = llm_cost_calculator.calculate(
        model_name=payload.model_name,
        input_tokens=payload.input_tokens,
        output_tokens=payload.output_tokens,
        cached_tokens=payload.cached_tokens,
    )

    result = {
        "usage": usage,
        "cost": cost,
    }

    record_id = await save_cost_record(
        current_user=current_user,
        cost_type="llm",
        cost_data=result,
        trace_id=get_current_trace_id(),
    )

    return {
        "success": True,
        "cost_type": "llm",
        "record_id": record_id,
        **result,
    }


# =========================================================
# TOOL COST
# =========================================================


@router.post("/tool")
async def calculate_tool_cost(
    payload: ToolUsageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    unit_price = get_tool_price(payload.tool_name)

    total_cost = unit_price * payload.quantity

    cost = {
        "tool_name": payload.tool_name,
        "quantity": payload.quantity,
        "unit_price": unit_price,
        "total_cost": round(
            total_cost,
            8,
        ),
    }

    record_id = await save_cost_record(
        current_user=current_user,
        cost_type="tool",
        cost_data=cost,
        trace_id=get_current_trace_id(),
    )

    return {
        "success": True,
        "cost_type": "tool",
        "record_id": record_id,
        "cost": cost,
    }


# =========================================================
# EMBEDDING COST
# =========================================================


@router.post("/embedding")
async def calculate_embedding_cost(
    payload: EmbeddingUsageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    price_per_1k = get_embedding_price(payload.model_name)

    total_cost = (payload.tokens / 1000) * price_per_1k

    cost = {
        "model_name": payload.model_name,
        "tokens": payload.tokens,
        "price_per_1k": price_per_1k,
        "total_cost": round(
            total_cost,
            8,
        ),
    }

    record_id = await save_cost_record(
        current_user=current_user,
        cost_type="embedding",
        cost_data=cost,
        trace_id=get_current_trace_id(),
    )

    return {
        "success": True,
        "cost_type": "embedding",
        "record_id": record_id,
        "cost": cost,
    }


# =========================================================
# WORKFLOW COST
# =========================================================


@router.post("/workflow")
async def calculate_workflow_cost(
    payload: WorkflowCostRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    result = workflow_cost_calculator.calculate(components=payload.components)

    record_id = await save_cost_record(
        current_user=current_user,
        cost_type="workflow",
        cost_data=result,
        trace_id=get_current_trace_id(),
    )

    return {
        "success": True,
        "cost_type": "workflow",
        "record_id": record_id,
        **result,
    }


# =========================================================
# INFRASTRUCTURE COST
# =========================================================


@router.post("/infrastructure")
async def calculate_infrastructure_cost(
    payload: InfrastructureCostRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    result = infrastructure_cost_calculator.calculate(
        compute_seconds=payload.compute_seconds,
        compute_rate_per_hour=(payload.compute_rate_per_hour),
        storage_gb_hours=(payload.storage_gb_hours),
        storage_rate_per_gb_hour=(payload.storage_rate_per_gb_hour),
    )

    record_id = await save_cost_record(
        current_user=current_user,
        cost_type="infrastructure",
        cost_data=result,
        trace_id=get_current_trace_id(),
    )

    return {
        "success": True,
        "cost_type": "infrastructure",
        "record_id": record_id,
        **result,
    }


# =========================================================
# BUDGET CHECK
# =========================================================


@router.post("/budget/check")
async def check_budget(
    payload: BudgetRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    result = budget_manager.check_budget(
        estimated_cost=payload.estimated_cost,
        budget=payload.budget,
    )

    return {
        "success": True,
        **result,
    }


# =========================================================
# MODEL COST OPTIMIZATION
# =========================================================


@router.post("/optimize")
async def optimize_model_cost(
    payload: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    candidates = payload.get(
        "candidates",
        [],
    )

    max_cost = payload.get("max_cost")

    result = cost_optimizer.choose_model(
        candidates=candidates,
        max_cost=max_cost,
    )

    return {
        "success": True,
        **result,
    }


# =========================================================
# GENERIC COST RECORD
# =========================================================


@router.post("/record")
async def record_cost(
    payload: CostRecordRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    record_id = await save_cost_record(
        current_user=current_user,
        cost_type=payload.cost_type,
        cost_data=payload.cost_data,
        trace_id=get_current_trace_id(),
    )

    return {
        "success": True,
        "record_id": record_id,
    }


# =========================================================
# GET COST RECORD
# =========================================================


@router.get("/{record_id}")
async def get_cost_record(
    record_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    try:

        database = MongoDB.get_database()

        document = await database["cost_records"].find_one({"_id": ObjectId(record_id)})

        if not document:

            raise HTTPException(
                status_code=404,
                detail="Cost record not found",
            )

        document["_id"] = str(document["_id"])

        return {
            "success": True,
            "record": document,
        }

    except HTTPException:
        raise

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=(f"Invalid cost record ID: " f"{str(exc)}"),
        ) from exc
