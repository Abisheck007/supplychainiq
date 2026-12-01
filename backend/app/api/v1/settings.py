from fastapi import APIRouter, Depends, HTTPException

from app.api.middleware.auth_middleware import get_current_user
from app.core.security.permissions import Permission
from app.core.security.policies import require_permission
from app.repositories.user_repository import UserRepository
from app.schemas.settings import (
    AppSettingsResponse,
    ChangePasswordRequest,
    ChangePasswordResponse,
)
from app.services.auth_service import AuthService
from app.services.audit_service import AuditService
from app.config import settings

router = APIRouter(
    prefix="/settings",
    tags=["Settings"],
)


@router.get(
    "",
    response_model=AppSettingsResponse,
)
async def get_settings(
    current_user: dict = Depends(require_permission(Permission.MANAGE_SETTINGS)),
) -> AppSettingsResponse:

    return AppSettingsResponse(
        app_name=settings.app_name,
        app_env=settings.app_env,
        debug=settings.debug,
        api_v1_prefix=settings.api_v1_prefix,
        access_token_expire_minutes=settings.access_token_expire_minutes,
        jwt_algorithm=settings.jwt_algorithm,
        mongo_db_name=settings.mongo_db_name,
        admin={
            "email": settings.admin_email,
            "full_name": settings.admin_full_name,
            "tenant_id": settings.admin_tenant_id,
        },
    )


@router.post(
    "/change-password",
    response_model=ChangePasswordResponse,
)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: dict = Depends(require_permission(Permission.MANAGE_SETTINGS)),
) -> ChangePasswordResponse:

    user = await UserRepository.find_by_id(
        user_id=current_user["user_id"],
        tenant_id=current_user["tenant_id"],
    )

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    if not AuthService.verify_password(
        payload.current_password,
        user["password_hash"],
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect",
        )

    updated_user = await UserRepository.update_by_id(
        user_id=current_user["user_id"],
        tenant_id=current_user["tenant_id"],
        updates={
            "password_hash": AuthService.hash_password(payload.new_password),
        },
    )

    if not updated_user:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    await AuditService.log(
        action="user.password_changed",
        user_id=current_user["user_id"],
        tenant_id=current_user["tenant_id"],
        resource_type="user",
        resource_id=str(updated_user["_id"]),
        status="success",
    )

    return ChangePasswordResponse(
        message="Password updated successfully",
    )
