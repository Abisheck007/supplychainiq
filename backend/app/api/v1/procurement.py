import logging
from typing import Any, Dict, List

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Query,
    status,
)

from app.dependencies import get_current_user
from app.guardrails.tool.tool_guardrail import run_tool_guardrail
from app.schemas.procurement import (
    PurchaseOrderCreateRequest,
    PurchaseOrderResponse,
)
from app.services.purchase_order_service import (
    PurchaseOrderError,
    PurchaseOrderReferenceError,
    PurchaseOrderService,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/procurement",
    tags=["Procurement"],
)


@router.get(
    "/purchase-orders",
    response_model=List[PurchaseOrderResponse],
    summary="List purchase orders",
)
async def list_purchase_orders(
    limit: int = Query(default=100, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    try:
        return await PurchaseOrderService.list_purchase_orders(
            tenant_id=tenant_id,
            limit=limit,
            skip=skip,
        )
    except Exception:
        logger.exception("Failed to list purchase orders")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve purchase orders.",
        )


@router.get(
    "/purchase-orders/{purchase_order_id}",
    response_model=PurchaseOrderResponse,
    summary="Get purchase order by ID",
)
async def get_purchase_order(
    purchase_order_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    try:
        order = await PurchaseOrderService.get_purchase_order(
            tenant_id=tenant_id,
            purchase_order_id=purchase_order_id,
        )
    except Exception:
        logger.exception("Failed to retrieve purchase order")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve purchase order.",
        )

    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Purchase order not found.",
        )

    return order


@router.post(
    "/purchase-orders",
    response_model=PurchaseOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create purchase order",
)
async def create_purchase_order(
    payload: PurchaseOrderCreateRequest,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
    ),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    # Direct API requests must obey the same registered tool policy.
    # Workflow-bound keys are reserved for verified workflow resumption.
    if idempotency_key.startswith("workflow:"):
        raise HTTPException(
            status_code=403, detail="Workflow idempotency keys are reserved."
        )
    decision, results = await run_tool_guardrail(
        tool_name="create_purchase_order",
        arguments=payload.model_dump(),
        user=current_user,
    )
    if decision == "approval_required":
        raise HTTPException(
            status_code=409,
            detail="Human approval required. Use the purchase replenishment workflow.",
        )
    if decision is not True:
        raise HTTPException(status_code=403, detail="Purchase order blocked by policy.")

    try:
        return await PurchaseOrderService.create_purchase_order(
            tenant_id=tenant_id,
            supplier_id=payload.supplier_id,
            product_id=payload.product_id,
            quantity=payload.quantity,
            amount=payload.amount,
            idempotency_key=idempotency_key,
        )

    except PurchaseOrderReferenceError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )

    except ValueError as exc:
        message = str(exc)

        if "idempotency key" in message.lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=message,
            )

        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=message,
        )

    except PurchaseOrderError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        )

    except Exception:
        logger.exception("Failed to create purchase order")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create purchase order.",
        )
