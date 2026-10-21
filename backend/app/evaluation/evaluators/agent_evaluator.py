from typing import Any, Dict, List


class AgentEvaluator:

    def evaluate(
        self,
        *,
        expected_agent: str,
        actual_agent: str,
        expected_tools: List[str] | None = None,
        actual_tools: List[str] | None = None,
        success: bool = True,
    ) -> Dict[str, Any]:

        expected_tools = expected_tools or []
        actual_tools = actual_tools or []

        agent_match = expected_agent == actual_agent

        expected_tool_set = set(expected_tools)

        actual_tool_set = set(actual_tools)

        if expected_tool_set:
            tool_match = expected_tool_set == actual_tool_set
        else:
            tool_match = True

        score = (
            (1.0 if agent_match else 0.0) * 0.5
            + (1.0 if tool_match else 0.0) * 0.3
            + (1.0 if success else 0.0) * 0.2
        )

        return {
            "evaluation_type": "agent",
            "score": round(score, 4),
            "passed": score >= 0.70,
            "metrics": {
                "agent_match": agent_match,
                "tool_match": tool_match,
                "execution_success": success,
            },
            "expected_agent": expected_agent,
            "actual_agent": actual_agent,
            "expected_tools": expected_tools,
            "actual_tools": actual_tools,
        }


agent_evaluator = AgentEvaluator()
