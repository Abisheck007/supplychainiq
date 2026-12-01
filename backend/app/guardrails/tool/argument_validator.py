from typing import Any


class ToolArgumentValidator:
    """
    Validates arguments supplied to enterprise tools.
    """

    REQUIRED_ARGUMENTS = {
        "get_inventory": [
            "product_id",
        ],
        "get_supplier": [
            "supplier_id",
        ],
        "get_shipment": [
            "shipment_id",
        ],
        "create_purchase_order": [
            "supplier_id",
            "product_id",
            "quantity",
            "amount",
        ],
        "adjust_inventory": [
            "product_id",
            "quantity",
            "reason",
        ],
        "update_supplier": [
            "supplier_id",
        ],
        "cancel_purchase_order": [
            "purchase_order_id",
            "reason",
        ],
    }

    @classmethod
    def validate(
        cls,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:

        required = cls.REQUIRED_ARGUMENTS.get(tool_name)

        if required is None:

            return {
                "valid": False,
                "reason": (
                    f"No argument schema registered " f"for tool '{tool_name}'."
                ),
            }

        missing = []

        for field in required:

            if (
                field not in arguments
                or arguments[field] is None
                or arguments[field] == ""
            ):
                missing.append(field)

        if missing:

            return {
                "valid": False,
                "reason": ("Missing required arguments: " + ", ".join(missing)),
            }

        # --------------------------------------------------
        # Quantity validation
        # --------------------------------------------------

        if "quantity" in arguments:

            try:
                quantity = float(arguments["quantity"])

                if quantity <= 0:

                    return {
                        "valid": False,
                        "reason": "Quantity must be greater than zero.",
                    }

            except (TypeError, ValueError):

                return {
                    "valid": False,
                    "reason": "Quantity must be numeric.",
                }

        # --------------------------------------------------
        # Amount validation
        # --------------------------------------------------

        if "amount" in arguments:

            try:
                amount = float(arguments["amount"])

                if amount <= 0:

                    return {
                        "valid": False,
                        "reason": "Amount must be greater than zero.",
                    }

            except (TypeError, ValueError):

                return {
                    "valid": False,
                    "reason": "Amount must be numeric.",
                }

        return {
            "valid": True,
            "reason": None,
        }


import math
from typing import Any


class ToolArgumentValidator:
    """
    Validates arguments supplied to enterprise tools.
    """

    REQUIRED_ARGUMENTS = {
        "get_inventory": [
            "product_id",
        ],
        "get_supplier": [
            "supplier_id",
        ],
        "get_shipment": [
            "shipment_id",
        ],
        "create_purchase_order": [
            "supplier_id",
            "product_id",
            "quantity",
            "amount",
        ],
        "adjust_inventory": [
            "product_id",
            "quantity",
            "reason",
        ],
        "update_supplier": [
            "supplier_id",
        ],
        "cancel_purchase_order": [
            "purchase_order_id",
            "reason",
        ],
    }

    @classmethod
    def validate(
        cls,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:

        required = cls.REQUIRED_ARGUMENTS.get(tool_name)

        if required is None:

            return {
                "valid": False,
                "reason": (
                    f"No argument schema registered " f"for tool '{tool_name}'."
                ),
            }

        missing = []

        for field in required:

            if (
                field not in arguments
                or arguments[field] is None
                or arguments[field] == ""
            ):
                missing.append(field)

        if missing:

            return {
                "valid": False,
                "reason": ("Missing required arguments: " + ", ".join(missing)),
            }

        for field in (
            "product_id",
            "supplier_id",
            "shipment_id",
            "purchase_order_id",
            "reason",
        ):
            if field in arguments:
                value = arguments[field]
                if not isinstance(value, str) or not value.strip():
                    return {
                        "valid": False,
                        "reason": f"{field} must be a nonempty string.",
                    }

        if "quantity" in arguments:
            quantity = arguments["quantity"]
            if type(quantity) is not int or quantity <= 0:
                return {
                    "valid": False,
                    "reason": "Quantity must be a positive integer.",
                }

        if "amount" in arguments:
            amount = arguments["amount"]
            try:
                valid = (
                    type(amount) in (int, float)
                    and math.isfinite(amount)
                    and amount > 0
                )
            except OverflowError:
                valid = False
            if not valid:
                return {
                    "valid": False,
                    "reason": "Amount must be a finite positive number.",
                }

        return {"valid": True, "reason": None}
