from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import get_current_user
from app.risk.scenario_service import scenario_service
from app.schemas.risk import RiskScenarioCreateRequest

router = APIRouter(
    prefix="/scenarios",
    tags=["Risk Scenarios"],
)


def get_tenant_id(user: dict[str, Any]) -> str:
    tenant_id = user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated tenant_id is required.",
        )

    return str(tenant_id)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
)
async def create_scenario(
    payload: RiskScenarioCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = get_tenant_id(current_user)

    try:
        scenario = await scenario_service.create_scenario(
            tenant_id=tenant_id,
            payload=payload.model_dump(),
        )

        return {
            "success": True,
            "message": "Risk scenario created successfully.",
            "scenario": scenario,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create risk scenario.",
        ) from exc


@router.get("")
async def list_scenarios(
    limit: int = Query(default=20, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = get_tenant_id(current_user)

    try:
        scenarios = await scenario_service.list_scenarios(
            tenant_id=tenant_id,
            limit=limit,
            skip=skip,
        )

        return {
            "success": True,
            "count": len(scenarios),
            "limit": limit,
            "skip": skip,
            "scenarios": scenarios,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve scenarios.",
        ) from exc


@router.get("/{scenario_id}")
async def get_scenario(
    scenario_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = get_tenant_id(current_user)

    try:
        scenario = await scenario_service.get_scenario(
            tenant_id=tenant_id,
            scenario_id=scenario_id,
        )

        if scenario is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Risk scenario not found.",
            )

        return {
            "success": True,
            "scenario": scenario,
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve risk scenario.",
        ) from exc
