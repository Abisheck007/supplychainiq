from fastapi import Depends, HTTPException

from app.api.middleware.auth_middleware import get_current_user


async def get_current_tenant(
    current_user: dict = Depends(get_current_user),
) -> str:

    tenant_id = current_user.get("tenant_id")

    if not tenant_id:
        raise HTTPException(
            status_code=403,
            detail="Tenant information is missing",
        )

    return tenant_id
