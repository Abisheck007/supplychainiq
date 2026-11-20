from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import get_current_user
from app.risk.risk_service import risk_service

router = APIRouter(
    prefix="/recommendations",
    tags=["Risk Recommendations"],
)


@router.get("")
async def list_recommendations(
    assessment_id: str | None = Query(default=None),
    severity: str | None = Query(
        default=None,
        description="Filter by low, medium, high or critical.",
    ),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Authenticated tenant_id is required.",
        )

    if severity is not None:
        severity = severity.strip().lower()

        if severity not in {"low", "medium", "high", "critical"}:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid severity filter.",
            )

    try:
        if assessment_id:
            assessment = await risk_service.get_assessment(
                tenant_id=str(tenant_id),
                assessment_id=assessment_id,
            )
        else:
            assessment = await risk_service.get_latest_assessment(str(tenant_id))

        if assessment is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No risk assessment found.",
            )

        recommendations = []

        for risk in assessment.get("risks", []):
            if severity and risk.get("severity") != severity:
                continue

            recommendations.append(
                {
                    "risk_category": risk.get("category"),
                    "risk_title": risk.get("title"),
                    "resource_type": risk.get("resource_type"),
                    "resource_id": risk.get("resource_id"),
                    "risk_score": risk.get("risk_score"),
                    "severity": risk.get("severity"),
                    "recommendations": risk.get("recommendations", []),
                }
            )

        return {
            "success": True,
            "assessment_id": assessment["assessment_id"],
            "count": len(recommendations),
            "severity_filter": severity,
            "recommendations": recommendations,
        }

    except HTTPException:
        raise

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve risk recommendations.",
        ) from exc
