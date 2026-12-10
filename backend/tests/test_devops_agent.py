import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone

from conftest import fire
from noc.devops_agent import DevOpsAgent
from noc.models import EventKind, Status

FIXED = lambda: datetime(2026, 12, 10, 9, 30, 15, tzinfo=timezone.utc)


def make(env_inc, auth="hmac", calls=None, status=200):
    def post(url, body, headers):
        calls.append((url, body, headers)); return status
    return DevOpsAgent("https://event-ai.us-east-1.api.aws/webhook/generic/ID", "s3cret", auth, post=post, now=FIXED)


def test_hmac_request_matches_the_documented_contract(env):
    inc = env.wf.ingest(env.target.inject("acme-retail", "orders", "bad_deploy"))
    inc.title = "5xx spike"
    calls: list = []
    assert make(inc, calls=calls).trigger(inc) == 200
    url, body, h = calls[0]
    ts = "2026-12-10T09:30:15.000Z"
    expected = base64.b64encode(hmac.new(b"s3cret", f"{ts}:{body.decode()}".encode(), hashlib.sha256).digest()).decode()
    assert h["x-amzn-event-signature"] == expected and h["x-amzn-event-timestamp"] == ts and h["Content-Type"] == "application/json"
    p = json.loads(body)
    assert p["eventType"] == "incident" and p["incidentId"] == inc.id and p["action"] == "created"
    assert p["title"] == "5xx spike" and p["service"] == "orders" and p["priority"] == "MEDIUM"      # severity not yet set -> default
    assert "5xxErrorRate=18" in p["description"] and "acme-retail" in p["description"], "context must be in description: data is ignored"
    assert "Authorization" not in h


def test_bearer_mode_and_priority_mapping(env):
    inc = env.wf.ingest(env.target.inject("acme-retail", "orders", "bad_deploy"))
    from noc.models import Severity
    inc.severity = Severity.CRITICAL
    calls: list = []
    make(inc, auth="bearer", calls=calls).trigger(inc)
    _, body, h = calls[0]
    assert h["Authorization"] == "Bearer s3cret" and "x-amzn-event-signature" not in h
    assert json.loads(body)["priority"] == "CRITICAL"


def test_from_env_only_when_configured(monkeypatch):
    monkeypatch.delenv("NOC_DEVOPS_AGENT_WEBHOOK_URL", raising=False)
    assert DevOpsAgent.from_env() is None
    monkeypatch.setenv("NOC_DEVOPS_AGENT_WEBHOOK_URL", "https://x"); monkeypatch.setenv("NOC_DEVOPS_AGENT_SECRET", "k")
    assert DevOpsAgent.from_env().auth == "hmac"


def test_workflow_triggers_it_records_the_call_and_survives_failure(env):
    calls: list = []
    env.wf.devops = make(None, calls=calls)
    inc = fire(env, "memory_leak")
    assert len(calls) == 1 and inc.status == Status.AWAITING_APPROVAL
    ev = [e for e in env.store.list_events(inc.id) if e.actor == "devops-agent"]
    assert ev and ev[0].kind == EventKind.TOOL_CALL and "not consumed" in ev[0].summary

    def boom(url, body, headers): raise OSError("network down")
    env.wf.devops = DevOpsAgent("https://x", "k", post=boom)
    inc2 = fire(env, "traffic_spike", resource="web")
    assert inc2.status == Status.AWAITING_APPROVAL, "a failing Frontier Agent must never block incident handling"
    assert any(e.kind == EventKind.ERROR and e.actor == "devops-agent" for e in env.store.list_events(inc2.id))
