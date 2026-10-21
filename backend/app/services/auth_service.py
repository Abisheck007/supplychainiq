from pwdlib import PasswordHash

from app.core.security.jwt import create_access_token
from app.core.security.roles import UserRole
from app.models.mongodb.user import build_user_document
from app.repositories.user_repository import UserRepository
from app.services.audit_service import AuditService

password_hash = PasswordHash.recommended()


class AuthService:
    """
    Authentication and user identity service.
    """

    @staticmethod
    def hash_password(password: str) -> str:
        return password_hash.hash(password)

    @staticmethod
    def verify_password(
        password: str,
        hashed_password: str,
    ) -> bool:
        return password_hash.verify(
            password,
            hashed_password,
        )

    @staticmethod
    async def create_user(
        *,
        email: str,
        password: str,
        full_name: str,
        tenant_id: str,
        role: UserRole,
    ) -> dict:

        email = email.lower().strip()

        existing_user = await UserRepository.find_by_email(
            email=email,
            tenant_id=tenant_id,
        )

        if existing_user:
            raise ValueError("A user with this email already exists in this tenant")

        user_document = build_user_document(
            email=email,
            password_hash=AuthService.hash_password(password),
            full_name=full_name,
            tenant_id=tenant_id,
            role=role,
        )

        user = await UserRepository.create(user_document)

        user_id = str(user["_id"])

        await AuditService.log(
            action="user.created",
            user_id=user_id,
            tenant_id=tenant_id,
            resource_type="user",
            resource_id=user_id,
        )

        return user

    @staticmethod
    async def authenticate(
        *,
        email: str,
        password: str,
        tenant_id: str,
    ) -> str:

        user = await UserRepository.find_by_email(
            email=email,
            tenant_id=tenant_id,
        )

        if not user:
            raise ValueError("Invalid credentials")

        if not user.get("is_active", False):
            raise ValueError("User account is inactive")

        if not AuthService.verify_password(
            password,
            user["password_hash"],
        ):
            await AuditService.log(
                action="user.login",
                user_id=str(user["_id"]),
                tenant_id=tenant_id,
                status="failed",
            )

            raise ValueError("Invalid credentials")

        user_id = str(user["_id"])

        token = create_access_token(
            subject=user_id,
            tenant_id=tenant_id,
            role=user["role"],
        )

        await AuditService.log(
            action="user.login",
            user_id=user_id,
            tenant_id=tenant_id,
            status="success",
        )

        return token
