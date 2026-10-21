from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from pydantic import BaseModel

from app.api.middleware.auth_middleware import (
    get_current_user,
)

from app.guardrails.input.input_guardrail import (
    run_input_guardrail,
)

from app.guardrails.output.output_guardrail import (
    run_output_guardrail,
)

from app.guardrails.tool.tool_guardrail import (
    run_tool_guardrail,
)

from app.services.guardrail_service import (
    GuardrailService,
)

from app.schemas.guardrails import (
    ToolGuardrailRequest,
)

from app.observability.tracing import (
    get_current_trace_id,
)

router = APIRouter(
    prefix="/guardrails",
    tags=["Guardrails"],
)


# ============================================================
# INPUT GUARDRAIL
# ============================================================


class GuardrailInputRequest(BaseModel):
    text: str


@router.post("/input")
async def test_input_guardrail(
    body: GuardrailInputRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Test the input guardrail pipeline.

    Flow:

        HTTP Request
            ↓
        OpenTelemetry HTTP Span
            ↓
        Input Guardrail
            ↓
        Guardrail Event
            ↓
        Response
    """

    text, results = await run_input_guardrail(
        body.text,
        user_id=current_user["user_id"],
        tenant_id=current_user["tenant_id"],
    )

    # --------------------------------------------------------
    # Persist every guardrail result
    # --------------------------------------------------------

    for result in results:

        await GuardrailService.record_result(
            result=result,
            user_id=current_user["user_id"],
            tenant_id=current_user["tenant_id"],
        )

    # --------------------------------------------------------
    # Find first blocking result
    # --------------------------------------------------------

    blocked = next(
        (result for result in results if not result.allowed),
        None,
    )

    # --------------------------------------------------------
    # Block request
    # --------------------------------------------------------

    if blocked:

        raise HTTPException(
            status_code=400,
            detail={
                "message": "Input blocked by guardrail",
                "check": blocked.check,
                "reason": blocked.reason,
                "trace_id": get_current_trace_id(),
            },
        )

    # --------------------------------------------------------
    # Successful validation
    # --------------------------------------------------------

    return {
        "allowed": True,
        "trace_id": get_current_trace_id(),
        "results": [result.model_dump() for result in results],
    }


# ============================================================
# OUTPUT GUARDRAIL
# ============================================================


class GuardrailOutputRequest(BaseModel):
    answer: str
    sources: list[str] | None = None


@router.post("/output")
async def test_output_guardrail(
    body: GuardrailOutputRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Test the output guardrail and redaction pipeline.
    """

    sanitized_text, results = await run_output_guardrail(
        body.answer,
        sources=body.sources,
    )

    # --------------------------------------------------------
    # Persist guardrail events
    # --------------------------------------------------------

    for result in results:

        await GuardrailService.record_result(
            result=result,
            user_id=current_user["user_id"],
            tenant_id=current_user["tenant_id"],
        )

    return {
        "allowed": True,
        "trace_id": get_current_trace_id(),
        "original_answer": body.answer,
        "sanitized_answer": sanitized_text,
        "results": [result.model_dump() for result in results],
    }


# ============================================================
# TOOL GUARDRAIL
# ============================================================


@router.post("/tool")
async def test_tool_guardrail(
    body: ToolGuardrailRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Test the tool guardrail pipeline.

    IMPORTANT:

    This endpoint only evaluates the tool request.

    It does NOT execute the actual enterprise tool.
    """

    decision, results = await run_tool_guardrail(
        tool_name=body.tool_name,
        arguments=body.arguments,
        user=current_user,
    )

    # --------------------------------------------------------
    # Persist every guardrail result
    # --------------------------------------------------------

    for result in results:

        await GuardrailService.record_result(
            result=result,
            user_id=current_user["user_id"],
            tenant_id=current_user["tenant_id"],
        )

    # --------------------------------------------------------
    # Blocked
    # --------------------------------------------------------

    if decision is False:

        return {
            "allowed": False,
            "decision": "blocked",
            "trace_id": get_current_trace_id(),
            "tool_name": body.tool_name,
            "results": [result.model_dump() for result in results],
        }

    # --------------------------------------------------------
    # Approval required
    # --------------------------------------------------------

    if decision == "approval_required":

        return {
            "allowed": False,
            "decision": "approval_required",
            "trace_id": get_current_trace_id(),
            "tool_name": body.tool_name,
            "results": [result.model_dump() for result in results],
        }

    # --------------------------------------------------------
    # Allowed
    # --------------------------------------------------------

    return {
        "allowed": True,
        "decision": "allowed",
        "trace_id": get_current_trace_id(),
        "tool_name": body.tool_name,
        "results": [result.model_dump() for result in results],
    }
