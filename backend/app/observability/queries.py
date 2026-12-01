"""Fixed PromQL catalog for the supplied OTel instruments.
Verify metric names against your Collector version before deployment.
"""
from __future__ import annotations

import json

from .config import ObservabilitySettings
from .schemas import Group

PERIOD_SECONDS = {"15m": 900, "1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800}
TREND_STEP = {"15m": 60, "1h": 120, "6h": 300, "24h": 900, "7d": 3600}
# Classic histogram base names; values are in ms as recorded by metrics.py.
# Edit this single catalog if your exporter uses a different suffix strategy.
NAMES = {
    "workflow": "supplychainiq_workflow_executions_total",
    "workflow_failures": "supplychainiq_workflow_failures_total",
    "workflow_duration": "supplychainiq_workflow_duration_v2_milliseconds",
    "agent": "supplychainiq_agent_executions_total",
    "tool": "supplychainiq_tool_executions_total",
    "tool_duration": "supplychainiq_tool_duration_milliseconds",
    "llm": "supplychainiq_llm_calls_total",
    "evaluation": "supplychainiq_evaluation_executions_total",
    "guardrail": "supplychainiq_guardrail_executions_total",
    "blocks": "supplychainiq_guardrail_blocks_total",
    "escalations": "supplychainiq_guardrail_escalations_total",
    "cost": "supplychainiq_cost_amount_USD_total",
    "cost_events": "supplychainiq_cost_events_total",
}


class Queries:
    def __init__(self, settings: ObservabilitySettings):
        self.labels = {"job": settings.prometheus_job}
        if settings.prometheus_service_label:
            self.labels[settings.prometheus_service_label] = settings.service_name

    def selector(self, name: str, **labels: str) -> str:
        merged = {**self.labels, **labels}
        return name + "{" + ",".join(f"{k}={json.dumps(v)}" for k, v in merged.items()) + "}"

    def increase(self, key: str, seconds: int, by: tuple[str, ...] = (), **labels: str) -> str:
        aggregate = "sum" + (" by (" + ",".join(by) + ")" if by else "")
        return f"{aggregate}(increase({self.selector(NAMES[key], **labels)}[{seconds}s]))"

    def duration(self, key: str, seconds: int, quantile: bool = False) -> str:
        base = NAMES[key]
        def inc(suffix: str) -> str:
            return f"increase({self.selector(base + suffix)}[{seconds}s])"
        if quantile:
            quantile_query = f"histogram_quantile(0.95, sum by (le) ({inc('_bucket')}))"
            if key == "workflow_duration":
                # Do not report a finite P95 when the rank is in +Inf.
                # Select the largest finite cumulative bucket independent of le formatting.
                def bucket_increase(operator: str) -> str:
                    selector = self.selector(base + "_bucket")
                    return f'increase({selector[:-1]},le{operator}"+Inf"}}[{seconds}s])'
                finite = f"max(sum by (le) ({bucket_increase('!=')}))"
                all_samples = f"sum({bucket_increase('=')})"
                return (f"({quantile_query}) and on() ({all_samples} > 0) "
                        f"and on() ({finite} >= 0.95 * {all_samples})")
            return quantile_query
        return f"sum({inc('_sum')}) / sum({inc('_count')})"

    def overview(self, seconds: int) -> dict[str, str]:
        return {
            "workflow_executions": self.increase("workflow", seconds),
            "workflow_successes": self.increase("workflow", seconds, workflow_status="success"),
            "workflow_failures": self.increase("workflow", seconds, workflow_status="failure"),
            "workflow_avg_duration_ms": self.duration("workflow_duration", seconds),
            "workflow_p95_duration_ms": self.duration("workflow_duration", seconds, True),
            "agent_executions": self.increase("agent", seconds),
            "tool_executions": self.increase("tool", seconds),
            "tool_p95_duration_ms": self.duration("tool_duration", seconds, True),
            "llm_calls": self.increase("llm", seconds),
            "guardrail_checks": self.increase("guardrail", seconds),
            "guardrail_blocks": self.increase("blocks", seconds),
            "guardrail_escalations": self.increase("escalations", seconds),
            "evaluation_executions": self.increase("evaluation", seconds),
            "cost_usd": self.increase("cost", seconds),
            "cost_events": self.increase("cost_events", seconds),
        }

    def breakdown(self, group: Group, seconds: int) -> dict[str, str]:
        catalog = {
            "workflows": {"executions": ("workflow", ("workflow_name", "workflow_status"))},
            "agents": {"executions": ("agent", ("agent_name",))},
            "tools": {"executions": ("tool", ("tool_name", "tool_status"))},
            "llm": {"calls": ("llm", ("llm_model",))},
            "guardrails": {"checks": ("guardrail", ("guardrail_type",)),
                           "blocks": ("blocks", ("guardrail_type", "guardrail_check")),
                           "escalations": ("escalations", ("guardrail_type", "guardrail_check"))},
            "evaluations": {"executions": ("evaluation", ("evaluation_type",))},
            "cost": {"amount_usd": ("cost", ("cost_type", "cost_model")),
                     "events": ("cost_events", ("cost_type", "cost_model"))},
        }
        # Bound result cardinality. Top 100 by observed increase, not a full inventory.
        return {name: f"topk(100, {self.increase(key, seconds, by)})"
                for name, (key, by) in catalog[group].items()}

    def trends(self, step: int) -> dict[str, str]:
        return {"workflow_executions": self.increase("workflow", step),
                "workflow_successes": self.increase("workflow", step, workflow_status="success"),
                "workflow_failures": self.increase("workflow", step, workflow_status="failure"),
                "llm_calls": self.increase("llm", step)}
