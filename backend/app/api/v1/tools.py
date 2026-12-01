from typing import Any, Dict

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    status,
)
from pydantic import BaseModel, Field

from app.dependencies import get_current_user
from app.tools.registry.tool_executor import (
    ToolExecutor,
    ToolPermissionDeniedError,
    ToolApprovalRequiredError,
    ToolExecutionError,
)

from app.reliability.exceptions import (
    CircuitOpenError,
    RetryExhaustedError,
)

from app.reliability.idempotency import (
    IdempotencyConflictError,
)

from app.reliability.timeout import (
    OperationTimeoutError,
)

router = APIRouter(
    prefix="/tools",
    tags=["Tools"],
)


# ==========================================================
# REQUEST SCHEMA
# ==========================================================


class ToolExecutionRequest(BaseModel):
    tool_name: str = Field(
        ...,
        description="Name of the registered tool to execute.",
    )

    arguments: Dict[str, Any] = Field(
        default_factory=dict,
        description="Arguments required by the tool.",
    )


# ==========================================================
# EXECUTE TOOL
# ==========================================================


@router.post("/execute")
async def execute_tool(
    body: ToolExecutionRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    idempotency_key: str | None = Header(
        default=None,
        alias="Idempotency-Key",
    ),
):
    """
    Execute a registered SupplyChainIQ tool.

    Flow:

        Request
          ↓
        Authentication
          ↓
        Idempotency-Key
          ↓
        Tool Executor
          ↓
        Tool Guardrail
          ↓
        Business Rules
          ↓
        Idempotency
          ↓
        Circuit Breaker
          ↓
        Retry
          ↓
        Timeout
          ↓
        Actual Tool
          ↓
        Result
    """

    executor = ToolExecutor()

    try:
        result = await executor.execute(
            tool_name=body.tool_name,
            arguments=body.arguments,
            user=current_user,
            idempotency_key=idempotency_key,
        )

        return result

    # ======================================================
    # AUTHORIZATION / TOOL PERMISSION
    # ======================================================

    except ToolPermissionDeniedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc

    # ======================================================
    # HUMAN APPROVAL REQUIRED
    # ======================================================

    except ToolApprovalRequiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    # ======================================================
    # IDEMPOTENCY CONFLICT
    # ======================================================

    except IdempotencyConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    # ======================================================
    # CIRCUIT BREAKER OPEN
    # ======================================================

    except CircuitOpenError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Tool execution temporarily unavailable.",
        ) from exc

    # ======================================================
    # RETRY EXHAUSTED
    # ======================================================

    except RetryExhaustedError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Tool execution temporarily unavailable.",
        ) from exc

    # ======================================================
    # OPERATION TIMEOUT
    # ======================================================

    except OperationTimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Tool execution timed out.",
        ) from exc

    # ======================================================
    # TOOL EXECUTION ERROR
    # ======================================================

    except ToolExecutionError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Tool execution failed.",
        ) from exc

    # ======================================================
    # BACKWARD-COMPATIBILITY ERRORS
    # ======================================================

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

    # ======================================================
    # UNEXPECTED ERROR
    # ======================================================

    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Tool execution failed.",
        ) from exc
