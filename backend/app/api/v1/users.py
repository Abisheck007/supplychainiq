from fastapi import APIRouter, Depends

from app.api.middleware.auth_middleware import get_current_user
from app.core.security.permissions import Permission
from app.core.security.policies import require_permission

router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


@router.get("/me")
async def get_me(
    current_user: dict = Depends(get_current_user),
):
    return current_user


@router.get(
    "/permissions-test",
)
async def permissions_test(
    current_user: dict = Depends(require_permission(Permission.MANAGE_USERS)),
):
    return {
        "message": "You have permission to manage users.",
        "user": current_user,
    }
