import logging
import re
import uuid
from app.observability.execution import run_instrumented_agent
from typing import Any

from app.agents.base.agent_context import AgentContext
from app.agents.inventory.agent import InventoryAgent
from app.agents.supplier.agent import SupplierAgent

logger = logging.getLogger(__name__)


class CopilotService:
    """
    Central orchestration service for SupplyChainIQ Copilot.

    Currently integrated:
        - InventoryAgent
        - SupplierAgent

    Other agents will be registered as their implementations
    become available.
    """

    def __init__(self) -> None:
        self._agents = {
            "inventory_agent": InventoryAgent(),
            "supplier_agent": SupplierAgent(),
        }

    # ---------------------------------------------------------
    # AGENT CAPABILITIES
    # ---------------------------------------------------------

    def get_capabilities(self) -> list[dict[str, Any]]:
        """Return currently integrated Copilot agents."""

        return [
            {
                "agent_name": agent.name,
                "description": agent.description,
                "available": True,
            }
            for agent in self._agents.values()
        ]

    # ---------------------------------------------------------
    # INTENT ROUTING
    # ---------------------------------------------------------

    @staticmethod
    def identify_agent(message: str) -> str | None:
        """
        Identify the agent required for a user message.

        This is deterministic keyword and ID-based routing.
        It does not use an LLM planner.
        """

        text = message.lower().strip()

        # Product IDs are strong inventory indicators.
        if re.search(r"\bp\d+\b", text, re.IGNORECASE):
            return "inventory_agent"

        # Supplier IDs are strong supplier indicators.
        if SupplierAgent._extract_supplier_id(text) is not None:
            return "supplier_agent"

        inventory_keywords = (
            "inventory",
            "stock",
            "available quantity",
            "stock level",
            "product availability",
            "product details",
        )

        supplier_keywords = (
            "supplier",
            "vendor",
            "supplier details",
            "supplier information",
            "vendor details",
        )

        inventory_match = any(keyword in text for keyword in inventory_keywords)

        supplier_match = any(keyword in text for keyword in supplier_keywords)

        # Avoid silently choosing an agent when the intent
        # clearly includes both domains.
        if inventory_match and supplier_match:
            return None

        if inventory_match:
            return "inventory_agent"

        if supplier_match:
            return "supplier_agent"

        return None

    # ---------------------------------------------------------
    # MAIN COPILOT EXECUTION
    # ---------------------------------------------------------

    async def process_message(
        self,
        *,
        message: str,
        user: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Route and execute a Copilot message.
        """

        message = message.strip()

        trace_id = str(uuid.uuid4())

        if not message:
            return {
                "success": False,
                "message": "Please enter a message.",
                "trace_id": trace_id,
                "error": "Empty message.",
            }

        if not user:
            return {
                "success": False,
                "message": "Authenticated user information is required.",
                "trace_id": trace_id,
                "error": "Missing user context.",
            }

        # -----------------------------------------------------
        # 1. IDENTIFY THE REQUIRED AGENT
        # -----------------------------------------------------

        agent_name = self.identify_agent(message)

        if agent_name is None:
            return {
                "success": False,
                "message": (
                    "I couldn't confidently identify the required "
                    "agent. Please specify whether your request is "
                    "about inventory or suppliers. Requests involving "
                    "both domains also need to be separated for now."
                ),
                "trace_id": trace_id,
                "error": "Unsupported or ambiguous intent.",
            }

        # -----------------------------------------------------
        # 2. GET THE AGENT
        # -----------------------------------------------------

        agent = self._agents.get(agent_name)

        if agent is None:
            return {
                "success": False,
                "message": "The requested agent is not available.",
                "trace_id": trace_id,
                "error": f"Agent not registered: {agent_name}",
            }

        # -----------------------------------------------------
        # 3. BUILD AGENT CONTEXT
        # -----------------------------------------------------

        context = AgentContext(
            user=user,
            trace_id=trace_id,
            request_id=trace_id,
            arguments={},
            metadata={
                "source": "copilot",
                "agent_name": agent_name,
            },
        )

        # -----------------------------------------------------
        # 4. EXECUTE THE AGENT
        # -----------------------------------------------------

        try:
            result = await run_instrumented_agent(
                agent,
                task=message,
                context=context,
                source="copilot",
            )

            # -------------------------------------------------
            # 5. NORMALIZE THE AGENT RESULT
            # -------------------------------------------------

            return {
                "success": result.success,
                "message": result.message,
                "agent_name": result.agent_name,
                "trace_id": result.trace_id or trace_id,
                "data": result.result,
                "tool_calls": result.tool_calls,
                "error": result.error,
            }

        except Exception:
            logger.exception(
                "Copilot execution failed. trace_id=%s agent=%s",
                trace_id,
                agent_name,
            )

            return {
                "success": False,
                "message": "Copilot could not complete your request.",
                "agent_name": agent_name,
                "trace_id": trace_id,
                "error": "Agent execution failed. Check backend logs.",
            }


copilot_service = CopilotService()
