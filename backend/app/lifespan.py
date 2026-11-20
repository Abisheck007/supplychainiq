from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database.mongodb.connection import MongoDB
from app.database.mongodb.indexes import create_indexes

from app.tools.inventory.tools import register_inventory_tools
from app.tools.supplier.tools import register_supplier_tools

from app.agents.base.agent_registry import agent_registry
from app.agents.inventory.agent import InventoryAgent
from app.agents.supplier.agent import SupplierAgent
from app.tools.procurement.tools import register_procurement_tools
from app.agents.procurement.agent import ProcurementAgent
from app.workflows.workflow_registry import register_default_workflows

# ============================================================
# OpenTelemetry
# ============================================================

from app.observability.telemetry import shutdown_telemetry


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application startup and shutdown lifecycle.

    Startup:
        1. Connect to MongoDB
        2. Create database indexes
        3. Register tools
        4. Register agents
        5. Start application

    Shutdown:
        1. Clear agent registry
        2. Flush/shutdown OpenTelemetry
        3. Disconnect MongoDB
        4. Stop application
    """

    print("[Startup] Starting SupplyChainIQ...")

    # =========================================================
    # MongoDB
    # =========================================================

    await MongoDB.connect()

    print("[MongoDB] Connected successfully")

    # =========================================================
    # Database indexes
    # =========================================================

    await create_indexes()

    print("[MongoDB] Indexes created successfully")

    # =========================================================
    # Tool registration
    # =========================================================

    register_inventory_tools()
    print("[Startup] Inventory tools registered")

    register_supplier_tools()
    print("[Startup] Supplier tools registered")

    register_procurement_tools()
    print("[Startup] Procurement tools registered")

    # ==========================================``===============
    # Agent registration
    # =========================================================

    agent_registry.register(InventoryAgent())

    print("[Startup] Inventory agent registered")

    agent_registry.register(SupplierAgent())

    print("[Startup] Supplier agent registered")

    agent_registry.register(ProcurementAgent())
    print("[Startup] Procurement agent registered")

    register_default_workflows()
    print("[Startup] Default workflows registered")

    # =========================================================
    # Application ready
    # =========================================================

    print("[Startup] SupplyChainIQ started successfully")

    # ---------------------------------------------------------
    # Application runs here
    # ---------------------------------------------------------

    yield

    # =========================================================
    # Shutdown
    # =========================================================

    print("[Shutdown] Shutting down SupplyChainIQ...")

    # =========================================================
    # Clear agent registry
    # =========================================================

    agent_registry.clear()

    print("[Shutdown] Agent registry cleared")

    # =========================================================
    # OpenTelemetry shutdown
    #
    # Flushes pending telemetry and shuts down the
    # OpenTelemetry providers/exporters.
    # =========================================================

    shutdown_telemetry()

    print("[Shutdown] OpenTelemetry stopped")

    # =========================================================
    # MongoDB shutdown
    # =========================================================

    await MongoDB.disconnect()

    print("[Shutdown] MongoDB disconnected")

    print("[Shutdown] SupplyChainIQ stopped")
