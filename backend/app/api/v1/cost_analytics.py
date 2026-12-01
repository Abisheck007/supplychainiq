"""Read-only cost analytics subrouter for the existing /costs router.

Register with router.include_router(analytics_router) in costs.py
BEFORE its catch-all @router.get("/{record_id}") route.
"""

from __future__ import annotations

from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from app.cost.cost_analytics import (
    CostAnalytics,
    make_cost_window,
)

from app.database.mongodb.connection import MongoDB
from app.dependencies import get_current_user

analytics_router = APIRouter(tags=["Cost Analysis"])


def _tenant_id(
    current_user: dict[str, Any],
) -> str:

    tenant = current_user.get("tenant_id")

    user = (
        current_user.get("user_id") or current_user.get("id") or current_user.get("sub")
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Unable to identify authenticated user",
        )

    if not tenant or not str(tenant).strip():
        raise HTTPException(
            status_code=403,
            detail="A tenant is required for cost analytics",
        )

    return str(tenant)


def _analytics() -> CostAnalytics:
    return CostAnalytics(MongoDB.get_database()["cost_records"])


# ==========================================================
# COST SUMMARY
# ==========================================================


@analytics_router.get("/summary")
async def get_cost_summary(
    days: int = Query(
        30,
        ge=1,
        le=365,
    ),
    cost_type: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    model_name: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    workflow_id: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    return await _analytics().summary(
        _tenant_id(current_user),
        make_cost_window(days),
        cost_type=cost_type,
        model_name=model_name,
        workflow_id=workflow_id,
    )


# ==========================================================
# COST HISTORY
# ==========================================================


@analytics_router.get("/history")
async def get_cost_history(
    days: int = Query(
        30,
        ge=1,
        le=365,
    ),
    page: int = Query(
        1,
        ge=1,
        le=1000,
    ),
    page_size: int = Query(
        20,
        ge=1,
        le=100,
    ),
    cost_type: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    model_name: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    workflow_id: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    return await _analytics().history(
        _tenant_id(current_user),
        make_cost_window(days),
        page=page,
        page_size=page_size,
        cost_type=cost_type,
        model_name=model_name,
        workflow_id=workflow_id,
    )


# ==========================================================
# DAILY COST TRENDS
# ==========================================================


@analytics_router.get("/trends")
async def get_cost_trends(
    days: int = Query(
        30,
        ge=1,
        le=365,
    ),
    cost_type: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    model_name: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    workflow_id: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    return await _analytics().trends(
        _tenant_id(current_user),
        make_cost_window(days),
        cost_type=cost_type,
        model_name=model_name,
        workflow_id=workflow_id,
    )


# ==========================================================
# COST BREAKDOWN
# ==========================================================


@analytics_router.get("/breakdown")
async def get_cost_breakdown(
    days: int = Query(
        30,
        ge=1,
        le=365,
    ),
    group_by: str = Query(
        "cost_type",
        pattern="^(cost_type|model|workflow)$",
    ),
    limit: int = Query(
        20,
        ge=1,
        le=100,
    ),
    cost_type: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    model_name: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    workflow_id: str | None = Query(
        None,
        min_length=1,
        max_length=128,
    ),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    return await _analytics().breakdown(
        _tenant_id(current_user),
        make_cost_window(days),
        group_by=group_by,
        limit=limit,
        cost_type=cost_type,
        model_name=model_name,
        workflow_id=workflow_id,
    )
