from enum import Enum

from app.core.security.roles import UserRole


class Permission(str, Enum):
    VIEW_DASHBOARD = "view_dashboard"

    VIEW_INVENTORY = "view_inventory"
    MODIFY_INVENTORY = "modify_inventory"

    VIEW_SUPPLIERS = "view_suppliers"
    MODIFY_SUPPLIERS = "modify_suppliers"

    VIEW_PROCUREMENT = "view_procurement"
    CREATE_PURCHASE_ORDER = "create_purchase_order"
    APPROVE_PURCHASE_ORDER = "approve_purchase_order"

    VIEW_LOGISTICS = "view_logistics"
    MODIFY_LOGISTICS = "modify_logistics"

    VIEW_ANALYTICS = "view_analytics"

    RUN_FORECAST = "run_forecast"
    RUN_SCENARIO = "run_scenario"

    VIEW_AGENTS = "view_agents"
    RUN_AGENTS = "run_agents"

    VIEW_AUDIT_LOGS = "view_audit_logs"

    MANAGE_USERS = "manage_users"
    MANAGE_ROLES = "manage_roles"
    MANAGE_SETTINGS = "manage_settings"


ROLE_PERMISSIONS: dict[UserRole, set[Permission]] = {
    UserRole.ADMIN: set(Permission),
    UserRole.SUPPLY_CHAIN_MANAGER: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_INVENTORY,
        Permission.MODIFY_INVENTORY,
        Permission.VIEW_SUPPLIERS,
        Permission.MODIFY_SUPPLIERS,
        Permission.VIEW_PROCUREMENT,
        Permission.CREATE_PURCHASE_ORDER,
        Permission.APPROVE_PURCHASE_ORDER,
        Permission.VIEW_LOGISTICS,
        Permission.MODIFY_LOGISTICS,
        Permission.VIEW_ANALYTICS,
        Permission.RUN_FORECAST,
        Permission.RUN_SCENARIO,
        Permission.VIEW_AGENTS,
        Permission.RUN_AGENTS,
    },
    UserRole.PROCUREMENT_MANAGER: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_SUPPLIERS,
        Permission.VIEW_PROCUREMENT,
        Permission.CREATE_PURCHASE_ORDER,
        Permission.APPROVE_PURCHASE_ORDER,
        Permission.VIEW_ANALYTICS,
    },
    UserRole.INVENTORY_MANAGER: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_INVENTORY,
        Permission.MODIFY_INVENTORY,
        Permission.VIEW_ANALYTICS,
        Permission.RUN_FORECAST,
    },
    UserRole.PLANNER: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_INVENTORY,
        Permission.VIEW_SUPPLIERS,
        Permission.VIEW_PROCUREMENT,
        Permission.VIEW_LOGISTICS,
        Permission.VIEW_ANALYTICS,
        Permission.RUN_FORECAST,
        Permission.RUN_SCENARIO,
        Permission.RUN_AGENTS,
    },
    UserRole.ANALYST: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_INVENTORY,
        Permission.VIEW_SUPPLIERS,
        Permission.VIEW_PROCUREMENT,
        Permission.VIEW_LOGISTICS,
        Permission.VIEW_ANALYTICS,
    },
    UserRole.VIEWER: {
        Permission.VIEW_DASHBOARD,
        Permission.VIEW_INVENTORY,
        Permission.VIEW_SUPPLIERS,
        Permission.VIEW_ANALYTICS,
    },
}
