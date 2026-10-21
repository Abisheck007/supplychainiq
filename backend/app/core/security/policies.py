from app.core.security.permissions import (
    Permission,
    ROLE_PERMISSIONS,
)
from app.core.security.roles import UserRole

from fastapi import Depends, HTTPException

from app.api.middleware.auth_middleware import get_current_user


def has_permission(
    role: UserRole,
    permission: Permission,
) -> bool:
    """
    Check whether a role has a specific permission.
    """

    permissions = ROLE_PERMISSIONS.get(role, set())

    return permission in permissions


def get_role_permissions(
    role: UserRole,
) -> set[Permission]:
    """
    Return all permissions assigned to a role.
    """

    return ROLE_PERMISSIONS.get(role, set())


def require_permission(permission: Permission):

    async def permission_checker(
        current_user: dict = Depends(get_current_user),
    ) -> dict:

        role_value = current_user.get("role")

        try:
            role = UserRole(role_value)
        except ValueError as exc:
            raise HTTPException(
                status_code=403,
                detail="Invalid user role",
            ) from exc

        if not has_permission(role, permission):
            raise HTTPException(
                status_code=403,
                detail=f"Permission required: {permission.value}",
            )

        return current_user

    return permission_checker
