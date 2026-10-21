from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security.jwt import decode_access_token
from app.repositories.user_repository import UserRepository

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:

    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=401,
            detail=str(exc),
        ) from exc

    user_id = payload.get("sub")
    tenant_id = payload.get("tenant_id")

    if not user_id or not tenant_id:
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication token",
        )

    user = await UserRepository.find_by_id(
        user_id=user_id,
        tenant_id=tenant_id,
    )

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User no longer exists",
        )

    if not user.get("is_active", False):
        raise HTTPException(
            status_code=403,
            detail="User account is inactive",
        )

    return {
        "user_id": str(user["_id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "tenant_id": user["tenant_id"],
        "role": user["role"],
    }
