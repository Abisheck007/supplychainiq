from typing import Any, Dict

from bson import ObjectId

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from app.database.mongodb.connection import MongoDB
from app.dependencies import get_current_user

from app.evaluation.evaluation_engine import (
    evaluation_engine,
    EvaluationError,
)

from app.evaluation.feedback.feedback_processor import (
    feedback_processor,
)

from app.database.mongodb.evaluation import (
    build_evaluation_document,
)

from app.schemas.evaluations import (
    EvaluationRequest,
    FeedbackRequest,
)

router = APIRouter(
    prefix="/evaluations",
    tags=["Evaluations"],
)


@router.post("/run")
async def run_evaluation(
    payload: EvaluationRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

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

    try:

        result = await evaluation_engine.evaluate(
            evaluation_type=payload.evaluation_type,
            data=payload.data,
        )

        database = MongoDB.get_database()

        document = build_evaluation_document(
            evaluation_type=(payload.evaluation_type),
            user_id=user_id,
            tenant_id=tenant_id,
            input_data=payload.data,
            result=result,
            trace_id=payload.trace_id,
        )

        insert_result = await database["evaluations"].insert_one(document)

        return {
            **result,
            "evaluation_id": str(insert_result.inserted_id),
        }

    except EvaluationError as exc:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(f"Evaluation request failed: " f"{str(exc)}"),
        ) from exc


@router.get("/{evaluation_id}")
async def get_evaluation(
    evaluation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    try:

        database = MongoDB.get_database()

        document = await database["evaluations"].find_one(
            {"_id": ObjectId(evaluation_id)}
        )

        if not document:

            raise HTTPException(
                status_code=404,
                detail="Evaluation not found",
            )

        document["_id"] = str(document["_id"])

        return {
            "success": True,
            "evaluation": document,
        }

    except HTTPException:
        raise

    except Exception as exc:

        raise HTTPException(
            status_code=400,
            detail=(f"Invalid evaluation ID: " f"{str(exc)}"),
        ) from exc


@router.post("/feedback")
async def submit_feedback(
    payload: FeedbackRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):

    user_id = str(
        current_user.get(
            "user_id",
            current_user.get(
                "id",
                "unknown",
            ),
        )
    )

    try:

        feedback_id = await feedback_processor.save_feedback(
            user_id=user_id,
            evaluation_id=(payload.evaluation_id),
            rating=payload.rating,
            comment=payload.comment,
        )

        return {
            "success": True,
            "feedback_id": feedback_id,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=(f"Feedback submission failed: " f"{str(exc)}"),
        ) from exc
