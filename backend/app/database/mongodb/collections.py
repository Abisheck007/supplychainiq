from app.database.mongodb.connection import MongoDB


class Collections:
    """
    Centralized MongoDB collection references.
    """

    @staticmethod
    def agent_runs():
        return MongoDB.get_database()["agent_runs"]

    @staticmethod
    def llm_requests():
        return MongoDB.get_database()["llm_requests"]

    @staticmethod
    def evaluations():
        return MongoDB.get_database()["evaluations"]

    @staticmethod
    def cost_records():
        return MongoDB.get_database()["cost_records"]

    @staticmethod
    def user_feedback():
        return MongoDB.get_database()["user_feedback"]

    @staticmethod
    def evaluation_datasets():
        return MongoDB.get_database()["evaluation_datasets"]

    @staticmethod
    def model_versions():
        return MongoDB.get_database()["model_versions"]

    @staticmethod
    def prompt_versions():
        return MongoDB.get_database()["prompt_versions"]

    @staticmethod
    def guardrail_events():
        return MongoDB.get_database()["guardrail_events"]

    @staticmethod
    def users():
        return MongoDB.get_database()["users"]

    @staticmethod
    def audit_logs():
        return MongoDB.get_database()["audit_logs"]

    # ============================================================
    # IDEMPOTENCY
    # ============================================================

    @staticmethod
    def idempotency():
        return MongoDB.get_database()["idempotency_records"]

    # ============================================================

    # PURCHASE ORDERS
    # ============================================================

    @staticmethod
    def purchase_orders():
        return MongoDB.get_database()["purchase_orders"]
