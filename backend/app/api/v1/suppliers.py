from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import get_current_user
from app.schemas.supplier import SupplierResponse
from app.services.supplier_service import supplier_service

router = APIRouter(
    prefix="/suppliers",
    tags=["Suppliers"],
)


@router.get(
    "",
    response_model=List[SupplierResponse],
    summary="List suppliers",
)
async def list_suppliers(
    limit: int = Query(default=100, ge=1, le=500),
    skip: int = Query(default=0, ge=0),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """List suppliers for the authenticated tenant."""

    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    try:
        return await supplier_service.list_suppliers(
            tenant_id=tenant_id,
            limit=limit,
            skip=skip,
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve suppliers.",
        )


@router.get(
    "/{supplier_id}",
    response_model=SupplierResponse,
    summary="Get supplier by ID",
)
async def get_supplier(
    supplier_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Retrieve a supplier by ID within the authenticated tenant."""

    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated tenant context is missing.",
        )

    supplier = await supplier_service.get_supplier(
        supplier_id=supplier_id,
        tenant_id=tenant_id,
    )

    if supplier is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Supplier not found.",
        )

    return supplier
