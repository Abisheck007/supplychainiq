from app.agents.base.agent_context import AgentContext
from app.agents.base.agent_result import AgentResult
from app.agents.base.base_agent import BaseAgent


class SupplierAgent(BaseAgent):
    """
    SupplyChainIQ Supplier Agent.

    Responsible for supplier lookup and supplier information.
    """

    name = "supplier_agent"

    description = "Handles supplier information and supplier lookup tasks."

    async def run(
        self,
        task: str,
        context: AgentContext,
    ) -> AgentResult:
        """
        Execute a supplier-related task.
        """

        task = task.strip()

        if not task:
            return self.failure(
                message="Supplier task cannot be empty.",
                error="Empty task.",
                context=context,
            )

        # CHANGE: Read supplier_id from workflow arguments first
        supplier_id = (context.arguments or {}).get("supplier_id")

        # Fallback to extracting supplier ID from task text
        if not supplier_id:
            supplier_id = self._extract_supplier_id(task)

        if not supplier_id:
            return self.failure(
                message=(
                    "I could not determine the supplier ID "
                    "from the supplier request."
                ),
                error="Missing supplier_id.",
                context=context,
            )

        supplier_id = str(supplier_id).strip().upper()

        try:
            tool_result = await self.execute_tool(
                tool_name="get_supplier",
                arguments={
                    "supplier_id": supplier_id,
                },
                context=context,
            )

            return self.success(
                message=(
                    f"Supplier information retrieved " f"for supplier {supplier_id}."
                ),
                result=tool_result,
                context=context,
                tool_calls=[
                    {
                        "tool_name": "get_supplier",
                        "arguments": {
                            "supplier_id": supplier_id,
                        },
                    }
                ],
            )

        except Exception as exc:
            return self.failure(
                message="Supplier agent failed to execute the request.",
                error=str(exc),
                context=context,
            )

    @staticmethod
    def _extract_supplier_id(task: str) -> str | None:
        """
        Extract a supplier ID from the task.

        Examples:
        SUP001
        supplier SUP001
        get supplier SUP001
        """

        words = task.replace(",", " ").split()

        for word in words:
            cleaned = word.strip().upper()

            if cleaned.startswith("SUP") and cleaned[3:].isdigit():
                return cleaned

        return None
