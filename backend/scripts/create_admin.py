import asyncio

from app.config import settings
from app.core.security.roles import UserRole
from app.database.mongodb.connection import MongoDB
from app.services.auth_service import AuthService


async def main():

    print("[Admin] Connecting to MongoDB...")

    await MongoDB.connect()

    try:
        user = await AuthService.create_user(
            email=settings.admin_email,
            password=settings.admin_password,
            full_name=settings.admin_full_name,
            tenant_id=settings.admin_tenant_id,
            role=UserRole.ADMIN,
        )

        print()
        print("[Admin] Administrator created successfully")
        print(f"[Admin] Email: {user['email']}")
        print(f"[Admin] Tenant: {user['tenant_id']}")
        print(f"[Admin] User ID: {user['_id']}")

    except ValueError as exc:
        print(f"[Admin] {exc}")

    finally:
        await MongoDB.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
