import logging
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from app.dependencies import get_current_user
from app.governance.authorization import authorization_service
from app.governance.approval_service import approval_service
from app.governance.audit_service import audit_service
from app.schemas.governance import (
    ApprovalCreateRequest,
    ApprovalDecisionRequest,
)
from app.workflows.workflow_service import workflow_service
from app.workflows.workflow_models import WorkflowStatus

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/approvals",
    tags=["Approvals"],
)


def require_approval_permission(
    current_user: dict[str, Any],
) -> None:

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
    current_user: dict[str, Any] = Depends(get_current_user),
):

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
    summary="List approval requests with history",
)
async def list_approvals(
    approval_status: str | None = Query(
        default=None,
        alias="status",
        description="Filter by pending, approved or rejected",
    ),
    limit: int = Query(default=100, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
    current_user: dict[str, Any] = Depends(get_current_user),
):

    require_approval_permission(current_user)

    if not current_user.get("tenant_id"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    try:
        approvals = await approval_service.list_requests(
            user=current_user,
            status=approval_status,
            limit=limit,
            skip=skip,
        )

        return {
            "success": True,
            "count": len(approvals),
            "limit": limit,
            "skip": skip,
            "status_filter": approval_status,
            "approvals": approvals,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except HTTPException:
        raise

    except Exception as exc:
        logger.exception("Failed to retrieve approval history")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve approval history.",
        ) from exc


@router.post(
    "/{approval_id}/approve",
    summary="Approve an approval request",
)
async def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):

    require_approval_permission(current_user)

    try:
        result = await approval_service.approve(
            approval_id=approval_id,
            approver=current_user,
            comment=payload.comment,
        )

        # Update only the workflow linked to this approval.
        workflow = await workflow_service.get_by_approval_id(
            approval_id=approval_id,
            tenant_id=str(current_user["tenant_id"]),
        )

        if workflow:
            updated = await workflow_service.update_by_approval_id(
                approval_id=approval_id,
                tenant_id=str(current_user["tenant_id"]),
                expected_status=WorkflowStatus.WAITING_FOR_APPROVAL.value,
                updates={
                    "status": WorkflowStatus.APPROVED.value,
                    "approval_status": "approved",
                    "approved_by": current_user["user_id"],
                    "approved_at": result["approved_at"],
                },
            )

            if not updated:
                logger.warning(
                    "Approval %s was approved, but linked workflow "
                    "was not in waiting_for_approval state.",
                    approval_id,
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

    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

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
    current_user: dict[str, Any] = Depends(get_current_user),
):

    require_approval_permission(current_user)

    try:
        result = await approval_service.reject(
            approval_id=approval_id,
            approver=current_user,
            comment=payload.comment,
        )

        # A rejected workflow must never proceed to PO execution.
        workflow = await workflow_service.get_by_approval_id(
            approval_id=approval_id,
            tenant_id=str(current_user["tenant_id"]),
        )

        if workflow:
            updated = await workflow_service.update_by_approval_id(
                approval_id=approval_id,
                tenant_id=str(current_user["tenant_id"]),
                expected_status=WorkflowStatus.WAITING_FOR_APPROVAL.value,
                updates={
                    "status": WorkflowStatus.REJECTED.value,
                    "approval_status": "rejected",
                    "rejected_by": current_user["user_id"],
                    "rejected_at": result["rejected_at"],
                },
            )

            if not updated:
                logger.warning(
                    "Approval %s was rejected, but linked workflow "
                    "was not in waiting_for_approval state.",
                    approval_id,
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

    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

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
