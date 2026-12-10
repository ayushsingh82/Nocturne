"""AWS DevOps Agent (a Frontier Agent; docs now call it "AWS Ops Agent") as a PARALLEL investigator.

We trigger an investigation through the Agent Space's generic webhook. Per the AWS docs
(docs.aws.amazon.com/devopsagent .../invoking-devops-agent-through-webhook):
  * POST <webhook url>, JSON body {eventType:"incident", incidentId, action, priority, title, [description, timestamp, service, data]}
  * only title, description, priority and the incident reference reach the agent ("data" is ignored), so the
    useful context goes in `description`
  * HMAC mode: headers x-amzn-event-signature = base64(HMAC-SHA256(secret, "<timestamp>:<body>")) and
    x-amzn-event-timestamp ("%Y-%m-%dT%H:%M:%S.000Z");  Bearer mode: Authorization: Bearer <secret>
  * duplicate (timestamp, incidentId) messages are deduplicated

What this does NOT do: the docs do not describe a way to fetch the investigation result programmatically, so we
never consume its findings. Our own Strands Investigator stays the decision path; the DevOps Agent's analysis is
visible in its own Agent Space and is linked from the incident timeline. Never run this against real AWS yet:
untested (no access here). Enable with NOC_DEVOPS_AGENT_WEBHOOK_URL + NOC_DEVOPS_AGENT_SECRET [+ NOC_DEVOPS_AGENT_AUTH=hmac|bearer].
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import urllib.request
from datetime import datetime, timezone
from typing import Callable

from .models import Incident

PRIORITY = {"critical": "CRITICAL", "high": "HIGH", "medium": "MEDIUM", "low": "LOW"}


def _default_post(url: str, body: bytes, headers: dict[str, str]) -> int:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


class DevOpsAgent:
    def __init__(self, url: str, secret: str, auth: str = "hmac", post: Callable[[str, bytes, dict], int] = _default_post,
                 now: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        if auth not in ("hmac", "bearer"):
            raise ValueError("auth must be 'hmac' or 'bearer'")
        self.url, self.secret, self.auth, self._post, self._now = url, secret, auth, post, now

    @classmethod
    def from_env(cls) -> "DevOpsAgent | None":
        url, secret = os.getenv("NOC_DEVOPS_AGENT_WEBHOOK_URL"), os.getenv("NOC_DEVOPS_AGENT_SECRET")
        if not (url and secret):
            return None
        return cls(url, secret, os.getenv("NOC_DEVOPS_AGENT_AUTH", "hmac"))

    def payload(self, inc: Incident, timestamp: str) -> dict:
        a = inc.alert
        return {
            "eventType": "incident", "incidentId": inc.id, "action": "created",
            "priority": PRIORITY.get(inc.severity.value if inc.severity else "", "MEDIUM"),
            "title": inc.title or a.alarm_name, "timestamp": timestamp, "service": a.resource_id,
            "description": (f"Customer {inc.customer_id}. Alarm {a.alarm_name}: {a.metric}={a.value:g} (threshold {a.threshold:g}) "
                            f"on {a.resource_type} {a.resource_id} in {a.region}. Raised by the MSP AI NOC; investigate the root cause."),
        }

    def sign(self, timestamp: str, body: str) -> str:
        return base64.b64encode(hmac.new(self.secret.encode(), f"{timestamp}:{body}".encode(), hashlib.sha256).digest()).decode()

    def trigger(self, inc: Incident) -> int:
        """Returns the HTTP status (200 means queued). Raises on transport errors; the caller treats it as best-effort."""
        ts = self._now().strftime("%Y-%m-%dT%H:%M:%S.000Z")
        body = json.dumps(self.payload(inc, ts), separators=(",", ":"))
        headers = {"Content-Type": "application/json", "x-amzn-event-timestamp": ts}
        if self.auth == "hmac":
            headers["x-amzn-event-signature"] = self.sign(ts, body)
        else:
            headers["Authorization"] = f"Bearer {self.secret}"
        return self._post(self.url, body.encode(), headers)
