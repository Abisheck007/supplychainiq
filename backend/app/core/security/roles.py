from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    SUPPLY_CHAIN_MANAGER = "supply_chain_manager"
    PROCUREMENT_MANAGER = "procurement_manager"
    INVENTORY_MANAGER = "inventory_manager"
    PLANNER = "planner"
    ANALYST = "analyst"
    VIEWER = "viewer"
