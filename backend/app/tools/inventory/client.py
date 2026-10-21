from typing import Any


class InventoryClient:
    """
    SupplyChainIQ inventory data client.

    Phase 4:
        Uses demo data.

    Later:
        This client will connect to the actual inventory
        database / ERP / WMS integration.
    """

    def __init__(self):

        self._inventory = {
            "P1001": {
                "product_id": "P1001",
                "product_name": "Laptop",
                "warehouse_id": "WH001",
                "available_quantity": 250,
                "reserved_quantity": 50,
                "reorder_level": 100,
                "status": "healthy",
            },
            "P1002": {
                "product_id": "P1002",
                "product_name": "Keyboard",
                "warehouse_id": "WH001",
                "available_quantity": 75,
                "reserved_quantity": 25,
                "reorder_level": 100,
                "status": "low_stock",
            },
            "P1003": {
                "product_id": "P1003",
                "product_name": "Mouse",
                "warehouse_id": "WH002",
                "available_quantity": 500,
                "reserved_quantity": 100,
                "reorder_level": 150,
                "status": "healthy",
            },
        }

    async def get_inventory(
        self,
        product_id: str,
    ) -> dict[str, Any]:

        product = self._inventory.get(product_id)

        if product is None:

            raise ValueError(f"Product '{product_id}' was not found.")

        return product
