import pytest

from app.tools.registry.tool_executor import (
    ToolExecutor,
)
from app.tools.inventory.tools import (
    register_inventory_tools,
)


@pytest.mark.asyncio
async def test_get_inventory():

    register_inventory_tools()

    executor = ToolExecutor()

    result = await executor.execute(
        tool_name="get_inventory",
        arguments={"product_id": "P1001"},
        role="admin",
    )

    assert result["success"] is True

    assert result["tool_name"] == "get_inventory"

    assert result["result"]["product_id"] == "P1001"

    assert result["result"]["quantity"] == 250
