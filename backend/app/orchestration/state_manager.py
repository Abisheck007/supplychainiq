from enum import Enum


class OrchestrationState(str, Enum):

    CREATED = "created"

    PLANNING = "planning"

    PLANNED = "planned"

    ROUTING = "routing"

    EXECUTING = "executing"

    COMPLETED = "completed"

    FAILED = "failed"


class StateManager:
    """
    Maintains the lifecycle state of an orchestration request.
    """

    def __init__(self):

        self.state = OrchestrationState.CREATED

    def set_state(
        self,
        state: OrchestrationState,
    ) -> None:

        self.state = state

    def get_state(self) -> str:

        return self.state.value


state_manager = StateManager()
