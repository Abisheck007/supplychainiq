from typing import Any, Dict

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from opentelemetry import trace

from app.database.mongodb.connection import MongoDB
from app.dependencies import get_current_user
from app.evaluation.evaluation_engine import evaluation_engine, EvaluationError
from app.evaluation.feedback.feedback_processor import (
    feedback_processor,
    FeedbackNotFound,
)
from app.database.mongodb.evaluation import build_evaluation_document
from app.schemas.evaluations import EvaluationRequest, FeedbackRequest

from app.evaluation.workspace import (
    EvaluationKind,
    GateFilter,
    load_workspace,
    load_feedback_summary,
)

router = APIRouter(prefix="/evaluations", tags=["Evaluations"])


def _identity(user: Dict[str, Any]) -> tuple[str, str]:
    tenant = user.get("tenant_id")
    uid = user.get("user_id") or user.get("id")
    if not isinstance(tenant, str) or not tenant.strip():
        raise HTTPException(status_code=403, detail="Tenant required")
    if not isinstance(uid, str) or not uid.strip():
        raise HTTPException(status_code=401, detail="User identity required")
    return uid, tenant


@router.post("/run")
async def run_evaluation(
    payload: EvaluationRequest, current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id, tenant_id = _identity(current_user)
    try:
        result = await evaluation_engine.evaluate(
            evaluation_type=payload.evaluation_type, data=payload.data
        )
        document = build_evaluation_document(
            evaluation_type=payload.evaluation_type,
            user_id=user_id,
            tenant_id=tenant_id,
            input_data=payload.data,
            result=result,
            trace_id=payload.trace_id,
        )
        # Fail closed if the existing document builder fails to retain tenant ownership.
        if document.get("tenant_id") != tenant_id:
            raise RuntimeError("Evaluation document tenant mismatch")
        # Submitted evidence is not a verified agent execution. Keep caller trace
        # references separate from the actual server-side evaluation request trace.
        document["evidence_source"] = "client_submitted"
        context = trace.get_current_span().get_span_context()
        if context.is_valid:
            document["execution_trace_id"] = format(context.trace_id, "032x")
        inserted = await MongoDB.get_database()["evaluations"].insert_one(document)
        return {**result, "evaluation_id": str(inserted.inserted_id)}
    except EvaluationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail="Evaluation request failed"
        ) from exc


# Static route must be registered before the dynamic evaluation-ID route.
@router.get("/workspace")
async def get_workspace(
    days: int = Query(30, ge=1, le=365),
    evaluation_type: EvaluationKind | None = Query(None),
    gate: GateFilter | None = Query(None),
    page: int = Query(1, ge=1, le=1000),
    page_size: int = Query(10, ge=1, le=50),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    _, tenant_id = _identity(current_user)
    try:
        return await load_workspace(
            MongoDB.get_database()["evaluations"],
            tenant_id,
            days=days,
            kind=evaluation_type,
            gate=gate,
            page=page,
            page_size=page_size,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail="Evaluation workspace unavailable"
        ) from exc


@router.get("/{evaluation_id}")
async def get_evaluation(
    evaluation_id: str, current_user: Dict[str, Any] = Depends(get_current_user)
):
    _, tenant_id = _identity(current_user)
    if not ObjectId.is_valid(evaluation_id):
        raise HTTPException(status_code=400, detail="Invalid evaluation ID")
    try:
        document = await MongoDB.get_database()["evaluations"].find_one(
            {"_id": ObjectId(evaluation_id), "tenant_id": tenant_id}
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail="Evaluation retrieval failed"
        ) from exc
    if document is None:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    document["_id"] = str(document["_id"])
    return {"success": True, "evaluation": document}


@router.post("/feedback")
async def submit_feedback(
    payload: FeedbackRequest, current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id, tenant_id = _identity(current_user)
    if not ObjectId.is_valid(payload.evaluation_id):
        raise HTTPException(status_code=400, detail="Invalid evaluation ID")
    try:
        feedback_id = await feedback_processor.save_feedback(
            user_id=user_id,
            tenant_id=tenant_id,
            evaluation_id=str(ObjectId(payload.evaluation_id)),
            rating=payload.rating,
            comment=payload.comment,
        )
        return {"success": True, "feedback_id": feedback_id}
    except FeedbackNotFound as exc:
        raise HTTPException(status_code=404, detail="Evaluation not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail="Feedback submission failed"
        ) from exc


@router.get("/{evaluation_id}/feedback")
async def get_feedback_summary(
    evaluation_id: str, current_user: Dict[str, Any] = Depends(get_current_user)
):
    _, tenant_id = _identity(current_user)
    if not ObjectId.is_valid(evaluation_id):
        raise HTTPException(status_code=400, detail="Invalid evaluation ID")
    try:
        database = MongoDB.get_database()
        owned = await database["evaluations"].find_one(
            {"_id": ObjectId(evaluation_id), "tenant_id": tenant_id}, {"_id": 1}
        )
        if owned is None:
            raise HTTPException(status_code=404, detail="Evaluation not found")
        return await load_feedback_summary(
            database[feedback_processor.COLLECTION],
            tenant_id,
            str(ObjectId(evaluation_id)),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail="Feedback summary unavailable"
        ) from exc
