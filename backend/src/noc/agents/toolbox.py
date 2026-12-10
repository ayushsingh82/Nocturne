"""Read-only tools the investigator uses. Every call is recorded as a tool_call event (audit trail).

Agents get NO write tools. Fixes are executed only by the workflow, after policy + approval.
"""
from __future__ import annotations

import json

from ..models import EventKind, Incident
from ..recorder import Recorder
from ..targets.base import Target


class ToolBox:
    def __init__(self, target: Target, recorder: Recorder, inc: Incident, actor: str = "investigator"):
        self.target, self.rec, self.inc, self.actor = target, recorder, inc, actor

    def _log(self, name: str, result) -> None:
        self.rec.event(self.inc.id, EventKind.TOOL_CALL, self.actor, f"{name}({self.inc.alert.resource_id})",
                       {"tool": name, "read_only": True, "result": result})

    def get_metrics(self) -> dict:
        r = self.target.get_metrics(self.inc.customer_id, self.inc.alert.resource_id)
        self._log("get_metrics", r)
        return r

    def get_logs(self) -> list[str]:
        r = self.target.get_logs(self.inc.customer_id, self.inc.alert.resource_id)
        self._log("get_logs", r)
        return r

    def get_recent_deployments(self) -> list[dict]:
        r = self.target.get_recent_deployments(self.inc.customer_id, self.inc.alert.resource_id)
        self._log("get_recent_deployments", r)
        return r

    def as_strands_tools(self) -> list:
        """Wrap the methods as Strands @tool functions (used in bedrock mode)."""
        from strands import tool

        @tool
        def get_metrics() -> str:
            """Current CloudWatch metrics (CPU, memory, 5xx rate, request count) for the alerting resource."""
            return json.dumps(self.get_metrics())

        @tool
        def get_logs() -> str:
            """Most recent application log lines for the alerting resource."""
            return "\n".join(self.get_logs())

        @tool
        def get_recent_deployments() -> str:
            """Recent deployments (version, minutes ago, previous version) for the alerting resource."""
            return json.dumps(self.get_recent_deployments())

        return [get_metrics, get_logs, get_recent_deployments]
