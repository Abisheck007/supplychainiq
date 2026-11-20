from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import get_current_user
from app.risk.risk_service import risk_service

router = APIRouter(
    prefix="/risk",
    tags=["Risk Analysis"],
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
    "/assess",
    status_code=status.HTTP_201_CREATED,
)
async def create_risk_assessment(
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = get_tenant_id(current_user)

    try:
        assessment = await risk_service.create_assessment(tenant_id)

        return {
            "success": True,
            "message": "Risk assessment completed successfully.",
            "assessment": assessment,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to complete risk assessment.",
        ) from exc


@router.get("/assessments")
async def list_risk_assessments(
    limit: int = Query(default=20, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = get_tenant_id(current_user)

    try:
        assessments = await risk_service.list_assessments(
            tenant_id=tenant_id,
            limit=limit,
            skip=skip,
        )

        return {
            "success": True,
            "count": len(assessments),
            "limit": limit,
            "skip": skip,
            "assessments": assessments,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve risk assessments.",
        ) from exc


@router.get("/assessments/{assessment_id}")
async def get_risk_assessment(
    assessment_id: str,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = get_tenant_id(current_user)

    try:
        assessment = await risk_service.get_assessment(
            tenant_id=tenant_id,
            assessment_id=assessment_id,
        )

        if assessment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Risk assessment not found.",
            )

        return {
            "success": True,
            "assessment": assessment,
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve risk assessment.",
        ) from exc


@router.get("/summary")
async def get_risk_summary(
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = get_tenant_id(current_user)

    try:
        assessment = await risk_service.get_latest_assessment(tenant_id)

        if assessment is None:
            return {
                "success": True,
                "has_assessment": False,
                "total_risks": 0,
                "severity_summary": {
                    "low": 0,
                    "medium": 0,
                    "high": 0,
                    "critical": 0,
                },
                "category_summary": {},
                "message": "No risk assessment has been created yet.",
            }

        return {
            "success": True,
            "has_assessment": True,
            "assessment_id": assessment["assessment_id"],
            "total_risks": assessment["total_risks"],
            "severity_summary": assessment["severity_summary"],
            "category_summary": assessment["category_summary"],
            "created_at": assessment["created_at"],
        }

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve risk summary.",
        ) from exc
