import pytest
from app.agents.supplier.agent import SupplierAgent
from app.services.copilot_service import CopilotService


@pytest.mark.parametrize(
    "task, expected",
    [
        ("Show supplier SUP-1001", "SUP-1001"),
        ("Show supplier SUP1001", "SUP1001"),
        ("Show (sup-1001).", "SUP-1001"),
        ("SUP-1001", "SUP-1001"),
        ("SUP1001", "SUP1001"),
        ("SUP-1001-OTHER", None),
        ("XSUP-1001", None),
        ("No ID", None),
    ],
)
def test_supplier_id_parsing(task, expected):
    assert SupplierAgent._extract_supplier_id(task) == expected


@pytest.mark.parametrize(
    "task", ["SUP-1001", "SUP1001", "Show supplier information for SUP-1001"]
)
def test_supplier_intent(task):
    assert CopilotService.identify_agent(task) == "supplier_agent"


def test_inventory_routing_unchanged():
    assert CopilotService.identify_agent("Check P1001") == "inventory_agent"
