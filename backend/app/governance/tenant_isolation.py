from typing import Any

from fastapi import HTTPException, status


class TenantIsolation:

    @staticmethod
    def require_tenant(
        user: dict[str, Any],
    ) -> str:

        tenant_id = user.get("tenant_id")

        if not tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant context is missing.",
            )

        return str(tenant_id)

    @staticmethod
    def verify_resource(
        user: dict[str, Any],
        resource_tenant_id: str | None,
    ) -> None:

        user_tenant_id = TenantIsolation.require_tenant(user)

        if not resource_tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Resource tenant context is missing.",
            )

        if str(resource_tenant_id) != user_tenant_id:

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant resource access denied.",
            )

    @staticmethod
    def apply_filter(
        user: dict[str, Any],
        filters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        tenant_id = TenantIsolation.require_tenant(user)

        safe_filters = dict(filters or {})

        requested_tenant = safe_filters.get("tenant_id")

        if requested_tenant and str(requested_tenant) != tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant query denied.",
            )

        safe_filters["tenant_id"] = tenant_id

        return safe_filters
