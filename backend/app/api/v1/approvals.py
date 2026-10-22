import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user
from app.governance.authorization import authorization_service
from app.governance.approval_service import approval_service
from app.governance.audit_service import audit_service
from app.schemas.governance import (
    ApprovalCreateRequest,
    ApprovalDecisionRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/approvals",
    tags=["Approvals"],
)


def require_approval_permission(
    current_user: Dict[str, Any],
) -> None:
    """Require permission to review approval requests."""
    authorization_service.require_permission(
        current_user,
        "approval.approve",
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Create an approval request",
)
async def create_approval(
    payload: ApprovalCreateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Create a pending approval request."""

    if not current_user.get("tenant_id"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    try:
        approval_id = await approval_service.create_request(
            user=current_user,
            action=payload.action,
            resource=payload.resource,
            reason=payload.reason,
            payload=payload.payload,
            required_role=payload.required_role,
            trace_id=payload.trace_id,
        )

        await audit_service.record(
            user=current_user,
            event_type="approval_created",
            action=payload.action,
            resource=payload.resource,
            resource_id=approval_id,
            outcome="pending",
            reason=payload.reason,
            trace_id=payload.trace_id,
        )

        return {
            "success": True,
            "approval_id": approval_id,
            "status": "pending",
        }

    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Failed to create approval request")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create approval request.",
        ) from exc


@router.get(
    "",
    summary="List pending approval requests",
)
async def list_approvals(
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """List pending requests visible to the authenticated user."""

    require_approval_permission(current_user)

    try:
        approvals = await approval_service.list_pending(
            user=current_user,
        )

        return {
            "success": True,
            "count": len(approvals),
            "approvals": approvals,
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to list approval requests")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve approval requests.",
        ) from exc


@router.post(
    "/{approval_id}/approve",
    summary="Approve an approval request",
)
async def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Approve a pending request."""

    require_approval_permission(current_user)

    try:
        result = await approval_service.approve(
            approval_id=approval_id,
            approver=current_user,
            comment=payload.comment,
        )

        await audit_service.record(
            user=current_user,
            event_type="approval_decision",
            action="approve",
            resource="approval_request",
            resource_id=approval_id,
            outcome="approved",
            reason=payload.comment,
        )

        return {
            "success": True,
            **result,
        }

    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Failed to approve request")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to approve request.",
        ) from exc


@router.post(
    "/{approval_id}/reject",
    summary="Reject an approval request",
)
async def reject_request(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Reject a pending request."""

    require_approval_permission(current_user)

    try:
        result = await approval_service.reject(
            approval_id=approval_id,
            approver=current_user,
            comment=payload.comment,
        )

        await audit_service.record(
            user=current_user,
            event_type="approval_decision",
            action="reject",
            resource="approval_request",
            resource_id=approval_id,
            outcome="rejected",
            reason=payload.comment,
        )

        return {
            "success": True,
            **result,
        }

    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Failed to reject request")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to reject request.",
        ) from exc
