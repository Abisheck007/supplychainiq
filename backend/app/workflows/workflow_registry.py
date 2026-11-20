from typing import Any


class WorkflowRegistry:

    def __init__(self):
        self._workflows: dict[str, dict[str, Any]] = {}

    def register(
        self,
        name: str,
        description: str,
        steps: list[str],
    ) -> None:

        if name in self._workflows:
            raise ValueError(f"Workflow already registered: {name}")

        self._workflows[name] = {
            "name": name,
            "description": description,
            "steps": steps,
        }

    def get(self, name: str) -> dict[str, Any] | None:
        return self._workflows.get(name)

    def list_workflows(self) -> list[dict[str, Any]]:
        return list(self._workflows.values())


workflow_registry = WorkflowRegistry()


def register_default_workflows() -> None:

    if workflow_registry.get("purchase_replenishment"):
        return

    workflow_registry.register(
        name="purchase_replenishment",
        description=(
            "Check inventory, validate supplier, "
            "prepare purchase order and request approval."
        ),
        steps=[
            "inventory_agent",
            "supplier_agent",
            "procurement_agent",
        ],
    )
