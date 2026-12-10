"""Dashboard metrics, all derived from incidents + events.

Definitions (shown in the dashboard so judges can trust the numbers):
  MTTD            incident created_at - alarm fired_at                       (detection/ingest latency)
  MTTR            resolved_at - alarm fired_at                               (total, INCLUDES human approval wait)
  Agent time      MTTR - approval wait                                       (time the system itself needed)
  Baseline        mean of manually measured resolution times for that customer, else the configured baseline
  Time saved      baseline - MTTR, per resolved incident, floored at 0
  Cost avoided    time saved (min) x customer's cost_per_downtime_minute     (ESTIMATE, depends on that input)
  Automation rate resolved incidents / closed incidents (resolved + escalated + rejected)
  SLA compliance  resolved within the customer's SLA target / resolved
"""
from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from .models import AUDIT_KINDS, Customer, EventKind, Incident, Status, utcnow
from .store import Store

CLOSED = {Status.RESOLVED, Status.ESCALATED, Status.REJECTED}


def _secs(a: datetime | None, b: datetime | None) -> float | None:
    return (b - a).total_seconds() if a and b else None


def _pct(vals: list[float], p: float) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    return s[min(len(s) - 1, int(round(p * (len(s) - 1))))]


class Analytics:
    def __init__(self, store: Store):
        self.store = store

    # ---------------------------------------------------------------- helpers
    def _baseline_minutes(self, c: Customer | None, customer_id: str) -> tuple[float, str]:
        measured = [b.minutes for b in self.store.list_baselines(customer_id)]
        if measured:
            return statistics.mean(measured), f"measured manually ({len(measured)} runs)"
        return (c.baseline_mttr_minutes if c else 45.0), "configured estimate (record manual runs to replace it)"

    def _incidents(self, customer_id: str | None, hours: float | None) -> list[Incident]:
        since = utcnow() - timedelta(hours=hours) if hours else None
        return self.store.list_incidents(customer_id=customer_id, since=since)

    # ---------------------------------------------------------------- summary
    def summary(self, customer_id: str | None = None, hours: float | None = None) -> dict:
        incs = self._incidents(customer_id, hours)
        customers = {c.id: c for c in self.store.list_customers()}
        resolved = [i for i in incs if i.status == Status.RESOLVED and i.resolved_at]
        closed = [i for i in incs if i.status in CLOSED]

        mttr = [_secs(i.detected_at, i.resolved_at) for i in resolved]
        mttr = [m for m in mttr if m is not None]
        wait = {i.id: (_secs(i.proposed_at, i.approved_at) or 0.0) for i in resolved}
        agent_time = [max(0.0, (_secs(i.detected_at, i.resolved_at) or 0) - wait[i.id]) for i in resolved]
        mttd = [_secs(i.detected_at, i.created_at) for i in incs]
        mttd = [m for m in mttd if m is not None]

        saved_s, cost, within_sla = 0.0, 0.0, 0
        baseline_notes: dict[str, str] = {}
        base_cache: dict[str, tuple[float, str]] = {}
        for i in resolved:
            if i.customer_id not in base_cache:
                base_cache[i.customer_id] = self._baseline_minutes(customers.get(i.customer_id), i.customer_id)
            base_min, note = base_cache[i.customer_id]
            baseline_notes[i.customer_id] = note
            actual = _secs(i.detected_at, i.resolved_at) or 0
            s = max(0.0, base_min * 60 - actual)
            saved_s += s
            c = customers.get(i.customer_id)
            cost += (s / 60) * (c.cost_per_downtime_minute if c else 0)
            if c and actual <= c.sla_resolution_minutes * 60:
                within_sla += 1

        baseline_mean = statistics.mean(b[0] for b in base_cache.values()) if base_cache else None
        return {
            "scope": {"customer_id": customer_id, "window_hours": hours, "generated_at": utcnow().isoformat()},
            "counts": {
                "total": len(incs), "open": sum(1 for i in incs if i.status not in CLOSED),
                "awaiting_approval": sum(1 for i in incs if i.status == Status.AWAITING_APPROVAL),
                "resolved": len(resolved), "escalated": sum(1 for i in incs if i.status == Status.ESCALATED),
                "rejected": sum(1 for i in incs if i.status == Status.REJECTED),
            },
            "mttr_seconds": {"mean": statistics.mean(mttr) if mttr else None, "median": statistics.median(mttr) if mttr else None,
                             "p90": _pct(mttr, 0.9)},
            "agent_time_seconds_mean": statistics.mean(agent_time) if agent_time else None,
            "approval_wait_seconds_mean": statistics.mean(wait.values()) if wait else None,
            "mttd_seconds_mean": statistics.mean(mttd) if mttd else None,
            "baseline": {"mttr_minutes": baseline_mean, "sources": baseline_notes},
            "impact": {
                "time_saved_hours": saved_s / 3600,
                "estimated_cost_avoided": round(cost, 2),
                "note": "cost avoided is an estimate: time saved x the customer's configured cost per downtime minute",
            },
            "rates": {
                "automation_rate": len(resolved) / len(closed) if closed else None,
                "sla_compliance": within_sla / len(resolved) if resolved else None,
                "memory_assisted": sum(1 for i in incs if i.memory_hit_id) / len(incs) if incs else None,
                "verified_fix_rate": (sum(1 for i in incs if i.verified is True) / sum(1 for i in incs if i.verified is not None))
                                     if any(i.verified is not None for i in incs) else None,
            },
            "by_severity": dict(Counter(i.severity.value for i in incs if i.severity)),
            "by_category": dict(Counter(i.category for i in incs if i.category)),
            "by_action": dict(Counter(i.proposal.action.value for i in incs if i.proposal)),
            "by_customer": dict(Counter(i.customer_id for i in incs)),
            "agent_performance": self._agent_performance(incs),
        }

    def _agent_performance(self, incs: list[Incident]) -> dict:
        ids = {i.id for i in incs}
        per: dict[str, list[int]] = defaultdict(list)
        errors = 0
        for e in self.store.list_events(limit=100000):
            if e.incident_id not in ids:
                continue
            if e.duration_ms is not None:
                per[e.actor].append(e.duration_ms)
            if e.kind == EventKind.ERROR:
                errors += 1
        return {"avg_step_ms": {k: round(statistics.mean(v), 1) for k, v in per.items()}, "error_events": errors}

    # ---------------------------------------------------------------- time series
    def timeseries(self, customer_id: str | None = None, hours: float = 24, bucket_minutes: int = 60) -> list[dict]:
        incs = self._incidents(customer_id, hours)
        buckets: dict[datetime, list[Incident]] = defaultdict(list)
        step = bucket_minutes * 60
        for i in incs:
            ts = int(i.detected_at.timestamp()) // step * step
            buckets[datetime.fromtimestamp(ts, tz=i.detected_at.tzinfo)].append(i)
        out = []
        for ts in sorted(buckets):
            b = buckets[ts]
            m = [x for x in (_secs(i.detected_at, i.resolved_at) for i in b if i.status == Status.RESOLVED) if x is not None]
            out.append({"bucket_start": ts.isoformat(), "incidents": len(b), "resolved": len(m),
                        "escalated": sum(1 for i in b if i.status == Status.ESCALATED),
                        "mttr_seconds_mean": statistics.mean(m) if m else None})
        return out

    # ---------------------------------------------------------------- incident detail
    def incident_detail(self, incident_id: str) -> dict | None:
        inc = self.store.get_incident(incident_id)
        if not inc:
            return None
        events = self.store.list_events(incident_id=incident_id)
        total = _secs(inc.detected_at, inc.resolved_at)
        wait = _secs(inc.proposed_at, inc.approved_at)
        return {
            "incident": inc.model_dump(mode="json"),
            "timeline": [e.model_dump(mode="json") for e in events],
            "audit": [e.model_dump(mode="json") for e in events if e.kind in AUDIT_KINDS],
            "durations": {"mttr_seconds": total, "approval_wait_seconds": wait,
                          "agent_time_seconds": (total - (wait or 0)) if total is not None else None,
                          "mttd_seconds": _secs(inc.detected_at, inc.created_at)},
        }

    # ---------------------------------------------------------------- customer-facing report (Track 2 angle)
    def customer_report(self, customer_id: str, hours: float | None = 24 * 30) -> dict | None:
        c = self.store.get_customer(customer_id)
        if not c:
            return None
        s = self.summary(customer_id, hours)
        incs = [i for i in self._incidents(customer_id, hours) if i.status in CLOSED]
        return {
            "customer": {"id": c.id, "name": c.name, "tier": c.tier, "sla_resolution_minutes": c.sla_resolution_minutes},
            "period_hours": hours,
            "headline": {
                "incidents_handled": s["counts"]["total"], "resolved_automatically_with_approval": s["counts"]["resolved"],
                "needed_engineer": s["counts"]["escalated"] + s["counts"]["rejected"],
                "sla_compliance": s["rates"]["sla_compliance"], "mean_time_to_resolve_seconds": s["mttr_seconds"]["mean"],
                "engineer_hours_saved": s["impact"]["time_saved_hours"], "estimated_cost_avoided": s["impact"]["estimated_cost_avoided"],
            },
            "incidents": [{"id": i.id, "when": i.detected_at.isoformat(), "severity": i.severity.value if i.severity else None,
                           "status": i.status.value, "summary": i.summary} for i in incs],
        }
