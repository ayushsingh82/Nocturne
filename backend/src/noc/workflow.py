"""Incident workflow (state machine).

 ingest -> triage -> memory recall -> investigate -> propose fix -> policy check
        -> [AWAITING_APPROVAL: human approves] -> execute (narrow write role) -> verify -> report + learn

The run pauses at the approval gate and resumes on approve()/reject(). Every transition is
recorded, so the dashboard and audit trail are always complete.
"""
from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from . import policy
from .agents.runtime import AgentRuntime
from .config import Settings
from .devops_agent import DevOpsAgent
from .memory import IncidentMemory
from .models import ActionType, Alert, EventKind, Incident, Status, utcnow
from .recorder import Recorder
from .store import Store
from .targets.base import Target


class Workflow:
    def __init__(self, settings: Settings, store: Store, target: Target):
        self.s, self.store, self.target = settings, store, target
        self.rec = Recorder(store)
        if settings.memory == "agentcore" and settings.memory_id:
            from .memory_agentcore import AgentCoreMemory
            self.memory = AgentCoreMemory(store, settings)
        else:
            self.memory = IncidentMemory(store)
        self.agents = AgentRuntime(settings, target, self.rec)
        self._pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="incident")
        self._claim_lock = threading.Lock()
        self.devops = DevOpsAgent.from_env()      # optional Frontier Agent, triggered in parallel (see devops_agent.py)

    # ------------------------------------------------------------ entry points
    def ingest(self, alert: Alert) -> Incident:
        inc = Incident(id="INC-" + uuid.uuid4().hex[:8].upper(), customer_id=alert.customer_id, alert=alert,
                       title=alert.alarm_name, agent_mode=self.s.agent_mode,
                       detected_at=alert.fired_at, created_at=utcnow())
        self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.ALERT_RECEIVED, "system",
                       f"{alert.alarm_name} on {alert.resource_id} ({alert.metric}={alert.value:g}, threshold {alert.threshold:g})",
                       alert.model_dump(mode="json"))
        return inc

    def submit(self, alert: Alert) -> Incident:
        """Async: create the incident now, run the pipeline in the background."""
        inc = self.ingest(alert)
        self._pool.submit(self._safe_run, inc.id)
        return inc

    def _safe_run(self, incident_id: str) -> None:
        try:
            self.run(incident_id)
        except Exception as e:  # noqa: BLE001
            inc = self.store.get_incident(incident_id)
            if inc:
                inc.status = Status.ESCALATED
                self.store.save_incident(inc)
            self.rec.event(incident_id, EventKind.ERROR, "system", f"workflow error, escalated to a human: {e}", {"error": str(e)[:500]})

    # ------------------------------------------------------------ pipeline (until approval gate)
    def run(self, incident_id: str) -> Incident:
        inc = self._get(incident_id)
        inc.status = Status.INVESTIGATING
        self.store.save_incident(inc)

        with self.rec.timed() as t:
            tri = self.agents.triage(inc)
        inc.severity, inc.category, inc.title, inc.triaged_at = tri.severity, tri.category, tri.summary, utcnow()
        self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.TRIAGE, "triage", f"severity {tri.severity.value}, category {tri.category}",
                       tri.model_dump(mode="json"), t["ms"])

        if self.devops:
            try:
                status = self.devops.trigger(inc)
                self.rec.event(inc.id, EventKind.TOOL_CALL, "devops-agent",
                               f"AWS DevOps Agent investigation triggered via webhook (HTTP {status}); its analysis is in its Agent Space, "
                               "not consumed by this workflow", {"tool": "devops_agent_webhook", "read_only": True, "http_status": status})
            except Exception as e:  # noqa: BLE001 - best effort, never blocks the incident
                self.rec.event(inc.id, EventKind.ERROR, "devops-agent", f"could not trigger DevOps Agent: {e}", {"error": str(e)[:300]})

        hit = self.memory.recall(inc)
        if hit:
            inc.memory_hit_id = hit.incident_id
            self.rec.event(inc.id, EventKind.MEMORY_RECALL, "memory", hit.as_text(), hit.__dict__)
        else:
            self.rec.event(inc.id, EventKind.MEMORY_RECALL, "memory", "no similar resolved incident in memory")

        semantic = self.memory.recall_semantic(inc) if hasattr(self.memory, "recall_semantic") else []
        if semantic:
            self.rec.event(inc.id, EventKind.MEMORY_RECALL, "agentcore-memory",
                           f"AgentCore Memory returned {len(semantic)} related memories", {"memories": semantic})

        with self.rec.timed() as t:
            inv = self.agents.investigate(inc, hit)
        inv.evidence += [f"AgentCore Memory: {m}" for m in semantic]
        inc.root_cause, inc.evidence, inc.confidence = inv.root_cause, inv.evidence, inv.confidence
        if inv.category != "unknown":
            inc.category = inv.category
        self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.INVESTIGATION, "investigator", inv.root_cause, inv.model_dump(mode="json"), t["ms"])

        with self.rec.timed() as t:
            prop = self.agents.propose(inc, inv, hit)
        inc.proposal, inc.proposed_at = prop, utcnow()
        self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.FIX_PROPOSED, "remediator", f"{prop.action.value}: {prop.rationale}",
                       prop.model_dump(mode="json"), t["ms"])

        decision = policy.check(self.s, self.store.get_customer(inc.customer_id), inc.alert, prop, inv.confidence)
        self.rec.event(inc.id, EventKind.POLICY_CHECK, "policy", decision.reason,
                       {"allowed": decision.allowed, "requires_approval": decision.requires_approval})

        if not decision.allowed:
            return self._escalate(inc, decision.reason)
        if decision.requires_approval:
            inc.status = Status.AWAITING_APPROVAL
            self.store.save_incident(inc)
            self.rec.event(inc.id, EventKind.APPROVAL_REQUESTED, "system", f"waiting for a human to approve '{prop.action.value}'")
            return inc
        return self._execute(inc, actor="policy:auto")

    # ------------------------------------------------------------ human decisions
    def approve(self, incident_id: str, approver: str) -> Incident:
        inc = self._get(incident_id)
        if inc.status != Status.AWAITING_APPROVAL:
            raise ValueError(f"incident is {inc.status.value}, not awaiting approval")
        return self._execute(inc, actor=f"human:{approver}")

    def approve_async(self, incident_id: str, approver: str) -> Incident:
        """Claim the approval atomically, then execute + verify in the background (verification can take minutes)."""
        with self._claim_lock:
            inc = self._get(incident_id)
            if inc.status != Status.AWAITING_APPROVAL:
                raise ValueError(f"incident is {inc.status.value}, not awaiting approval")
            inc.status = Status.EXECUTING          # claimed: a second approve now gets a 409
            self.store.save_incident(inc)
        self._pool.submit(self._safe_execute, inc.id, f"human:{approver}")
        return inc

    def _safe_execute(self, incident_id: str, actor: str) -> None:
        try:
            self._execute(self._get(incident_id), actor=actor)
        except Exception as e:  # noqa: BLE001 - a failed fix must end in a human's hands, not a stuck "executing"
            inc = self.store.get_incident(incident_id)
            if inc:
                inc.status = Status.ESCALATED
                self.store.save_incident(inc)
            self.rec.event(incident_id, EventKind.ERROR, "executor", f"execution failed, escalated to a human: {e}", {"error": str(e)[:500]})
            self.rec.event(incident_id, EventKind.ESCALATED, "system", f"escalated to a human engineer: execution error: {e}")

    def reject(self, incident_id: str, approver: str, reason: str = "") -> Incident:
        with self._claim_lock:
            inc = self._get(incident_id)
            if inc.status != Status.AWAITING_APPROVAL:
                raise ValueError(f"incident is {inc.status.value}, not awaiting approval")
            inc.status = Status.REJECTED
            self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.REJECTED, f"human:{approver}", f"fix rejected. {reason}".strip(), {"reason": reason})
        return self._finish(inc)

    # ------------------------------------------------------------ execute / verify / finish
    def _execute(self, inc: Incident, actor: str) -> Incident:
        prop = inc.proposal
        assert prop is not None and prop.action != ActionType.ESCALATE
        customer = self.store.get_customer(inc.customer_id)
        inc.status, inc.approved_by, inc.approved_at = Status.EXECUTING, actor, utcnow()
        self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.APPROVED, actor, f"approved '{prop.action.value}' on {prop.target_resource}")

        with self.rec.timed() as t:
            inc.action_result = self.target.apply_action(inc.customer_id, prop.target_resource, prop.action)
        self.rec.event(inc.id, EventKind.FIX_EXECUTED, "executor", inc.action_result,
                       {"action": prop.action.value, "resource": prop.target_resource,
                        "role": (customer.write_role_arn if customer else "") or "write-role (not configured in simulation)"}, t["ms"])

        ok = self.target.alarm_state(inc.customer_id, inc.alert.resource_id) == "OK"
        inc.verified = ok
        self.rec.event(inc.id, EventKind.VERIFIED, "verifier", "alarm cleared, service healthy" if ok else "alarm still firing after the fix",
                       {"alarm_ok": ok})
        if ok:
            inc.status, inc.resolved_at = Status.RESOLVED, utcnow()
            self.store.save_incident(inc)
            return self._finish(inc)
        return self._escalate(inc, "verification failed: alarm still firing after the approved fix")

    def _escalate(self, inc: Incident, reason: str) -> Incident:
        inc.status = Status.ESCALATED
        self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.ESCALATED, "system", f"escalated to a human engineer: {reason}", {"reason": reason})
        return self._finish(inc)

    def _finish(self, inc: Incident) -> Incident:
        with self.rec.timed() as t:
            inc.summary = self.agents.summarize(inc)
        self.store.save_incident(inc)
        self.rec.event(inc.id, EventKind.REPORT, "reporter", inc.summary, {}, t["ms"])
        self.memory.remember(inc)
        return inc

    def _get(self, incident_id: str) -> Incident:
        inc = self.store.get_incident(incident_id)
        if inc is None:
            raise KeyError(incident_id)
        return inc
