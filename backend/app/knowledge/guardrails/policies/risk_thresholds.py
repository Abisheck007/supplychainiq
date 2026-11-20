"""
Risk thresholds for SupplyChainIQ tool actions.

These values are intentionally centralized so that business
policies are not scattered throughout individual agents.
"""

# Procurement thresholds in INR
PROCUREMENT_AUTO_APPROVAL_LIMIT = 100_000  # ₹1 lakh

PROCUREMENT_MANAGER_APPROVAL_LIMIT = 1_000_000  # ₹10 lakh

PROCUREMENT_EXECUTIVE_APPROVAL_LIMIT = 5_000_000  # ₹50 lakh


# Inventory thresholds
MAX_AUTO_STOCK_ADJUSTMENT = 1000


# Shipment thresholds
MAX_AUTO_SHIPMENT_VALUE = 500_000


# Supplier operations
SUPPLIER_AUTO_UPDATE_ALLOWED = True


# Destructive operations
DESTRUCTIVE_ACTIONS = {
    "delete_purchase_order",
    "cancel_purchase_order",
    "delete_supplier",
    "delete_inventory",
    "delete_shipment",
}
