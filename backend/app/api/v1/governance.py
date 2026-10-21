from typing import Any, Dict

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from app.dependencies import get_current_user

from app.governance.authorization import (
    authorization_service,
)

from app.governance.policy_engine import (
    policy_engine,
)

from app.governance.audit_service import (
    audit_service,
)

from app.governance.approval_service import (
    approval_service,
)

from app.schemas.governance import (
    PolicyCheckRequest,
    ApprovalCreateRequest,
    ApprovalDecisionRequest,
)

router = APIRouter(
    prefix="/governance",
    tags=["Governance & Security"],
)


# =========================================================
# AUTHORIZATION CHECK
# =========================================================


@router.get("/authorization/check")
async def authorization_check(
    permission: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    allowed = authorization_service.has_permission(
        current_user,
        permission,
    )

    return {
        "success": True,
        "user_id": current_user["user_id"],
        "tenant_id": current_user["tenant_id"],
        "role": current_user["role"],
        "permission": permission,
        "allowed": allowed,
    }


# =========================================================
# POLICY CHECK
# =========================================================


@router.post("/policy/check")
async def check_policy(
    payload: PolicyCheckRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    decision = policy_engine.evaluate(
        user=current_user,
        action=payload.action,
        resource=payload.resource,
        amount=payload.amount,
        metadata=payload.metadata,
    )

    await audit_service.record(
        user=current_user,
        event_type="policy_check",
        action=payload.action,
        resource=payload.resource,
        outcome=decision.decision,
        reason=decision.reason,
        metadata=decision.metadata,
    )

    return {
        "success": True,
        "decision": decision.to_dict(),
    }


# =========================================================
# CREATE APPROVAL
# =========================================================


@router.post("/approvals")
async def create_approval(
    payload: ApprovalCreateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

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


# =========================================================
# LIST PENDING APPROVALS
# =========================================================


@router.get("/approvals")
async def list_approvals(
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    authorization_service.require_permission(
        current_user,
        "approval.approve",
    )

    approvals = await approval_service.list_pending(
        user=current_user,
    )

    return {
        "success": True,
        "count": len(approvals),
        "approvals": approvals,
    }


# =========================================================
# APPROVE
# =========================================================


@router.post("/approvals/{approval_id}/approve")
async def approve_request(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    authorization_service.require_permission(
        current_user,
        "approval.approve",
    )

    try:

        result = await approval_service.approve(
            approval_id=approval_id,
            approver=current_user,
            comment=payload.comment,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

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


# =========================================================
# REJECT
# =========================================================


@router.post("/approvals/{approval_id}/reject")
async def reject_request(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    authorization_service.require_permission(
        current_user,
        "approval.approve",
    )

    try:

        result = await approval_service.reject(
            approval_id=approval_id,
            approver=current_user,
            comment=payload.comment,
        )

    except ValueError as exc:

        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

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


# =========================================================
# AUDIT EVENTS
# =========================================================


@router.get("/audit")
async def list_audit_events(
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    authorization_service.require_permission(
        current_user,
        "audit.read",
    )

    events = await audit_service.list_events(
        user=current_user,
    )

    return {
        "success": True,
        "count": len(events),
        "events": events,
    }
