"""Domain models. Everything the dashboard shows is derived from these."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ActionType(str, Enum):
    """The ONLY write actions the remediator may propose (allow-list)."""
    RESTART_SERVICE = "restart_service"
    SCALE_OUT = "scale_out"
    ROLLBACK_DEPLOYMENT = "rollback_deployment"
    ESCALATE = "escalate"  # hand to a human, no automated write


class Status(str, Enum):
    RECEIVED = "received"
    INVESTIGATING = "investigating"
    AWAITING_APPROVAL = "awaiting_approval"
    EXECUTING = "executing"
    RESOLVED = "resolved"
    ESCALATED = "escalated"   # needs a human (verify failed, rejected, or no safe fix)
    REJECTED = "rejected"


OPEN_STATUSES = {Status.RECEIVED, Status.INVESTIGATING, Status.AWAITING_APPROVAL, Status.EXECUTING}


class Alert(BaseModel):
    customer_id: str
    alarm_name: str
    resource_id: str
    resource_type: str = "ecs_service"
    metric: str
    value: float
    threshold: float
    region: str = "us-east-1"
    fired_at: datetime = Field(default_factory=utcnow)


class Triage(BaseModel):
    severity: Severity
    category: str = Field(description="e.g. memory, capacity, deployment, network, unknown")
    summary: str
    impacted_resource: str


class Investigation(BaseModel):
    root_cause: str
    category: str
    evidence: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class FixProposal(BaseModel):
    action: ActionType
    rationale: str
    risk: str = Field(description="One sentence on what could go wrong")
    target_resource: str


class Incident(BaseModel):
    id: str
    customer_id: str
    alert: Alert
    status: Status = Status.RECEIVED
    severity: Severity | None = None
    category: str | None = None
    title: str = ""
    root_cause: str | None = None
    evidence: list[str] = Field(default_factory=list)
    confidence: float | None = None
    proposal: FixProposal | None = None
    approved_by: str | None = None
    action_result: str | None = None
    verified: bool | None = None
    summary: str | None = None
    memory_hit_id: str | None = None      # similar past incident that informed this one
    agent_mode: str = "offline"           # offline | bedrock
    # Timestamps drive MTTD / MTTR. detected_at = when the alarm fired.
    detected_at: datetime
    created_at: datetime
    triaged_at: datetime | None = None
    proposed_at: datetime | None = None
    approved_at: datetime | None = None
    resolved_at: datetime | None = None


class EventKind(str, Enum):
    ALERT_RECEIVED = "alert_received"
    TRIAGE = "triage"
    MEMORY_RECALL = "memory_recall"
    TOOL_CALL = "tool_call"
    INVESTIGATION = "investigation"
    FIX_PROPOSED = "fix_proposed"
    POLICY_CHECK = "policy_check"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVED = "approved"
    REJECTED = "rejected"
    FIX_EXECUTED = "fix_executed"
    VERIFIED = "verified"
    ESCALATED = "escalated"
    REPORT = "report"
    ERROR = "error"


# Events that change customer systems or record a human/policy decision. These form the audit trail.
AUDIT_KINDS = {
    EventKind.POLICY_CHECK, EventKind.APPROVED, EventKind.REJECTED,
    EventKind.FIX_EXECUTED, EventKind.ESCALATED, EventKind.TOOL_CALL,
}


class Event(BaseModel):
    id: int | None = None
    incident_id: str
    ts: datetime = Field(default_factory=utcnow)
    kind: EventKind
    actor: str                 # agent name, "human:<who>", "policy", "system"
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    duration_ms: int | None = None


class Customer(BaseModel):
    id: str
    name: str
    tier: str = "standard"
    sla_resolution_minutes: float = 30.0       # SLA target for time-to-resolve
    baseline_mttr_minutes: float = 45.0        # manual MTTR before the agent (override with measured baselines)
    cost_per_downtime_minute: float = 100.0    # used to estimate downtime cost avoided
    read_role_arn: str = ""                    # cross-account read-only role (investigation)
    write_role_arn: str = ""                   # narrow write role (approved fixes only)
    external_id: str = ""                      # STS ExternalId (confused-deputy protection for cross-account roles)
    region: str = "us-east-1"


class Baseline(BaseModel):
    """A manually measured resolution time, recorded during the measurement phase."""
    id: int | None = None
    customer_id: str
    fault: str
    minutes: float
    note: str = ""
    recorded_at: datetime = Field(default_factory=utcnow)
