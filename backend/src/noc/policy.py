"""Policy engine: decides whether a proposed fix may run, and whether a human must approve it."""
from __future__ import annotations

from dataclasses import dataclass

from .config import Settings
from .models import ActionType, Alert, Customer, FixProposal

EXECUTABLE = {ActionType.RESTART_SERVICE, ActionType.SCALE_OUT, ActionType.ROLLBACK_DEPLOYMENT}
LOW_RISK = {ActionType.RESTART_SERVICE, ActionType.SCALE_OUT}  # rollback is never auto-approved


@dataclass
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    reason: str


def check(settings: Settings, customer: Customer | None, alert: Alert,
          proposal: FixProposal, confidence: float) -> PolicyDecision:
    if customer is None:
        return PolicyDecision(False, True, "unknown customer: no tenant configuration")
    if proposal.action not in EXECUTABLE:
        return PolicyDecision(False, True, f"'{proposal.action.value}' is not an automated action; handing to a human")
    if proposal.target_resource != alert.resource_id:
        return PolicyDecision(False, True, "fix targets a different resource than the alert (blast radius)")
    if confidence < settings.min_confidence_to_propose:
        return PolicyDecision(False, True, f"confidence {confidence:.0%} below minimum {settings.min_confidence_to_propose:.0%}")
    auto = (settings.auto_approve_low_risk and customer.id in settings.auto_approve_customers
            and proposal.action in LOW_RISK)
    return PolicyDecision(True, not auto,
                          "auto-approved: low-risk action for opted-in customer" if auto
                          else "allowed; human approval required before execution")
