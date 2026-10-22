from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import get_current_user
from app.services.dashboard_service import DashboardService

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


def _get_tenant_id(current_user) -> str | None:
    """Support user objects or dictionaries returned by authentication."""

    if isinstance(current_user, dict):
        tenant_id = current_user.get("tenant_id")
    else:
        tenant_id = getattr(current_user, "tenant_id", None)

    return str(tenant_id) if tenant_id else None


@router.get("/summary")
async def get_dashboard_summary(
    current_user=Depends(get_current_user),
):
    tenant_id = _get_tenant_id(current_user)

    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user has no tenant_id.",
        )

    try:
        return await DashboardService.get_summary(tenant_id)

    except HTTPException:
        raise

    except Exception:
        # Log the actual exception server-side before investigating.
        # Do not expose database details to the client.
        import logging

        logging.getLogger(__name__).exception("Failed to load dashboard summary")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to load dashboard summary.",
        )
