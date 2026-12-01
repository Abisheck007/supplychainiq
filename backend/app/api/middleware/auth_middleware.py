from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security.jwt import decode_access_token
from app.repositories.user_repository import UserRepository

security = HTTPBearer(auto_error=False)


def _unauthenticated() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="Invalid or expired authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _identifier(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> dict:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise _unauthenticated()

    try:
        payload = decode_access_token(credentials.credentials)
    except ValueError as exc:
        raise _unauthenticated() from exc

    user_id = payload.get("sub")
    tenant_id = payload.get("tenant_id")
    if not _identifier(user_id) or not _identifier(tenant_id):
        raise _unauthenticated()

    user = await UserRepository.find_by_id(user_id=user_id, tenant_id=tenant_id)
    if (
        not user
        or str(user.get("_id")) != user_id
        or user.get("tenant_id") != tenant_id
    ):
        raise _unauthenticated()
    if user.get("is_active") is not True:
        raise HTTPException(status_code=403, detail="User account is inactive")

    # Current database role is authoritative, including role downgrades after
    # token issuance. Never trust the signed token's historical role for access.
    role = user.get("role")
    if not _identifier(role):
        raise HTTPException(status_code=403, detail="Invalid user role")

    return {
        "user_id": str(user["_id"]),
        "email": user["email"],
        "full_name": user["full_name"],
        "tenant_id": user["tenant_id"],
        "role": role,
    }
