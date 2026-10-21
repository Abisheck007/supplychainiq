from typing import Any

from fastapi import HTTPException, status


class AuthorizationService:
    """
    Centralized authorization service for SupplyChainIQ.

    Authentication answers:
        Who are you?

    Authorization answers:
        Are you allowed to perform this action?
    """

    # ---------------------------------------------------------
    # ROLE HIERARCHY
    # ---------------------------------------------------------

    ROLE_LEVELS = {
        "analyst": 10,
        "planner": 20,
        "inventory_manager": 30,
        "supplier_manager": 30,
        "logistics_manager": 30,
        "procurement_manager": 40,
        "executive": 50,
        "admin": 100,
    }

    # ---------------------------------------------------------
    # RESOURCE PERMISSIONS
    # ---------------------------------------------------------

    PERMISSIONS = {
        "inventory.read": {
            "analyst",
            "planner",
            "inventory_manager",
            "procurement_manager",
            "admin",
        },
        "inventory.write": {
            "inventory_manager",
            "admin",
        },
        "supplier.read": {
            "analyst",
            "supplier_manager",
            "procurement_manager",
            "admin",
        },
        "supplier.write": {
            "supplier_manager",
            "admin",
        },
        "procurement.read": {
            "analyst",
            "planner",
            "procurement_manager",
            "admin",
        },
        "procurement.write": {
            "procurement_manager",
            "admin",
        },
        "logistics.read": {
            "analyst",
            "planner",
            "logistics_manager",
            "admin",
        },
        "logistics.write": {
            "logistics_manager",
            "admin",
        },
        "governance.read": {
            "admin",
            "executive",
        },
        "governance.manage": {
            "admin",
        },
        "approval.approve": {
            "procurement_manager",
            "executive",
            "admin",
        },
        "audit.read": {
            "admin",
            "executive",
        },
    }

    @classmethod
    def has_permission(
        cls,
        user: dict[str, Any],
        permission: str,
    ) -> bool:

        role = user.get("role")

        allowed_roles = cls.PERMISSIONS.get(permission)

        if not allowed_roles:
            return False

        return role in allowed_roles

    @classmethod
    def require_permission(
        cls,
        user: dict[str, Any],
        permission: str,
    ) -> None:

        if not cls.has_permission(user, permission):

            role = user.get("role")

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "message": "Permission denied",
                    "permission": permission,
                    "role": role,
                },
            )

    @classmethod
    def has_role(
        cls,
        user: dict[str, Any],
        required_role: str,
    ) -> bool:

        role = user.get("role")

        if role not in cls.ROLE_LEVELS:
            return False

        if required_role not in cls.ROLE_LEVELS:
            return False

        return cls.ROLE_LEVELS[role] >= cls.ROLE_LEVELS[required_role]


authorization_service = AuthorizationService()
