"""Amazon Bedrock AgentCore Memory adapter.

Design: the local store stays the source of truth for the STRUCTURED recall the workflow acts on
(what fix worked). AgentCore Memory is a managed, semantic layer on top:
  remember(): also writes an event (incident + outcome) per customer actor
  recall_semantic(): retrieves related long-term memories and shows them as extra evidence
All AgentCore calls are best-effort: a failure is logged and never blocks an incident.

Untested against real AgentCore (no credentials here). The call shapes match the installed
bedrock-agentcore SDK signatures; the namespace must match the memory's strategy configuration
(NOC_MEMORY_NAMESPACE), and extraction/consolidation is asynchronous, so a fresh event may not
be retrievable for a while.
"""
from __future__ import annotations

import logging

from .config import Settings
from .memory import IncidentMemory
from .models import Incident, Status
from .store import Store

log = logging.getLogger(__name__)


class AgentCoreMemory(IncidentMemory):
    def __init__(self, store: Store, settings: Settings, client=None):
        super().__init__(store)
        self.s = settings
        if client is None:
            from bedrock_agentcore.memory import MemoryClient
            client = MemoryClient(region_name=settings.region)
        self.client = client

    def _namespace(self, customer_id: str) -> str:
        return self.s.memory_namespace.format(customer_id=customer_id)

    def remember(self, inc: Incident) -> None:
        super().remember(inc)
        if not inc.proposal or inc.status not in (Status.RESOLVED, Status.ESCALATED):
            return
        outcome = "resolved and verified" if inc.status == Status.RESOLVED else "NOT resolved, escalated to a human"
        try:
            self.client.create_event(
                memory_id=self.s.memory_id, actor_id=f"customer-{inc.customer_id}", session_id=inc.id,
                messages=[
                    (f"Incident on {inc.alert.resource_type} {inc.alert.resource_id}: {inc.alert.alarm_name} "
                     f"({inc.alert.metric}={inc.alert.value:g}). Root cause: {inc.root_cause}.", "USER"),
                    (f"Action {inc.proposal.action.value} was applied and the incident was {outcome}.", "ASSISTANT"),
                ])
        except Exception as e:  # noqa: BLE001
            log.warning("AgentCore Memory write failed (non-fatal): %s", e)

    def recall_semantic(self, inc: Incident, top_k: int = 3) -> list[str]:
        try:
            recs = self.client.retrieve_memories(
                memory_id=self.s.memory_id, namespace=self._namespace(inc.customer_id), top_k=top_k,
                query=f"{inc.alert.alarm_name} {inc.alert.metric} on {inc.alert.resource_type}: what fixed this before?")
        except Exception as e:  # noqa: BLE001
            log.warning("AgentCore Memory read failed (non-fatal): %s", e)
            return []
        out = []
        for r in recs or []:
            c = r.get("content")
            text = c.get("text") if isinstance(c, dict) else c
            if text:
                out.append(str(text)[:300])
        return out
