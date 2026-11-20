from fastapi import APIRouter, Depends, HTTPException, Query

from app.dependencies import get_current_user
from app.schemas.workflows import PurchaseReplenishmentRequest
from app.workflows.workflow_engine import (
    workflow_engine,
    WorkflowExecutionError,
)
from app.workflows.workflow_service import workflow_service
from app.database.mongodb.collections import Collections
from app.governance.authorization import authorization_service
from bson import ObjectId

router = APIRouter(
    prefix="/workflows",
    tags=["Workflows"],
)


@router.post("/execute")
async def execute_workflow(
    payload: PurchaseReplenishmentRequest,
    current_user: dict = Depends(get_current_user),
):

    # Current tool permissions overlap for admin.
    # Use an explicit authorization policy before broadening roles.
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="This workflow currently requires an admin role.",
        )

    try:
        return await workflow_engine.execute_purchase_replenishment(
            payload=payload.model_dump(),
            user=current_user,
        )

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    except WorkflowExecutionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Workflow execution failed.",
        ) from exc


@router.get("")
async def list_workflows(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict = Depends(get_current_user),
):

    workflows = await workflow_service.list(
        tenant_id=str(current_user["tenant_id"]),
        limit=limit,
    )

    return {
        "success": True,
        "count": len(workflows),
        "workflows": workflows,
    }


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: str,
    current_user: dict = Depends(get_current_user),
):

    workflow = await workflow_service.get(
        workflow_id=workflow_id,
        tenant_id=str(current_user["tenant_id"]),
    )

    if not workflow:
        raise HTTPException(
            status_code=404,
            detail="Workflow not found.",
        )

    return {
        "success": True,
        "workflow": workflow,
    }


@router.post("/{workflow_id}/resume")
async def resume_workflow(
    workflow_id: str,
    current_user: dict = Depends(get_current_user),
):
    try:
        return await workflow_engine.resume_approved_purchase_replenishment(
            workflow_id=workflow_id,
            user=current_user,
        )

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except WorkflowExecutionError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to resume workflow.",
        ) from exc
