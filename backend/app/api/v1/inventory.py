import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user
from app.schemas.inventory import InventoryResponse
from app.services.inventory_service import InventoryService

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"],
)

inventory_service = InventoryService()


@router.get(
    "/{product_id}",
    response_model=InventoryResponse,
    summary="Get inventory by product ID",
)
async def get_inventory(
    product_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    try:
        inventory = await inventory_service.get_inventory(
            product_id=product_id,
            tenant_id=tenant_id,
        )
    except Exception:
        logger.exception("Failed to retrieve inventory")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve inventory.",
        )

    if inventory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found in inventory.",
        )

    return inventory
