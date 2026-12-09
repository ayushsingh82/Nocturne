"""Incident memory: remembers what fixed what, so a repeat incident is recognised.

Local implementation scores similarity on (resource type, metric, category). The production
adapter would write the same records to Amazon Bedrock AgentCore Memory (semantic strategy);
the interface (recall / remember) is what the workflow depends on.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Incident, Status
from .store import Store


@dataclass
class MemoryHit:
    incident_id: str
    score: float
    root_cause: str
    action: str
    resolved: bool

    def as_text(self) -> str:
        outcome = "and it resolved the incident" if self.resolved else "but it did NOT resolve it"
        return f"Similar past incident {self.incident_id} (match {self.score:.0%}): root cause '{self.root_cause}'; action '{self.action}' {outcome}."


class IncidentMemory:
    def __init__(self, store: Store):
        self.store = store

    def recall(self, inc: Incident, min_score: float = 0.6) -> MemoryHit | None:
        best: MemoryHit | None = None
        for m in self.store.list_memory():
            if m["incident_id"] == inc.id:
                continue
            score = 0.0
            score += 0.4 if m["metric"] == inc.alert.metric else 0
            score += 0.3 if m["resource_type"] == inc.alert.resource_type else 0
            score += 0.2 if m.get("category") and m.get("category") == inc.category else 0
            score += 0.1 if m["customer_id"] == inc.customer_id else 0
            if score >= min_score and m.get("resolved"):  # only learn from fixes that worked
                if best is None or score > best.score:
                    best = MemoryHit(m["incident_id"], score, m["root_cause"], m["action"], m["resolved"])
        return best

    def remember(self, inc: Incident) -> None:
        if not inc.proposal or inc.status not in (Status.RESOLVED, Status.ESCALATED):
            return
        self.store.save_memory(inc.id, inc.customer_id, {
            "metric": inc.alert.metric, "resource_type": inc.alert.resource_type,
            "category": inc.category, "root_cause": inc.root_cause or "",
            "action": inc.proposal.action.value, "resolved": inc.status == Status.RESOLVED,
        })
