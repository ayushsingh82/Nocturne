"""The AgentCore Runtime entrypoint, exercised through its real HTTP contract (/ping, /invocations) locally."""
import importlib
import pathlib
import sys

import pytest
from starlette.testclient import TestClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("NOC_DB_PATH", ":memory:")
    monkeypatch.delenv("NOC_STORE", raising=False)
    sys.modules.pop("agentcore_app", None)
    m = importlib.import_module("agentcore_app")
    return TestClient(m.app), m


def test_ping_and_full_ingest_approve_flow(client):
    c, m = client
    assert c.get("/ping").json()["status"] == "Healthy"
    alert = m.workflow.target.inject("acme-retail", "orders", "bad_deploy").model_dump(mode="json")
    inc = c.post("/invocations", json={"action": "ingest", "alert": alert}).json()
    assert inc["status"] == "awaiting_approval" and inc["proposal"]["action"] == "rollback_deployment"
    done = c.post("/invocations", json={"action": "approve", "incident_id": inc["id"], "approver": "dana"}).json()
    assert done["status"] == "resolved" and done["verified"] is True
    again = c.post("/invocations", json={"action": "approve", "incident_id": inc["id"], "approver": "dana"}).json()
    assert "not awaiting approval" in again["error"]


def test_reject_flow(client):
    c, m = client
    alert = m.workflow.target.inject("acme-retail", "svc", "memory_leak").model_dump(mode="json")
    inc = c.post("/invocations", json={"action": "ingest", "alert": alert}).json()
    r = c.post("/invocations", json={"action": "reject", "incident_id": inc["id"], "approver": "bob", "reason": "later"}).json()
    assert r["status"] == "rejected"


def test_bad_input_returns_errors_not_500s(client):
    c, _ = client
    for payload, needle in [({"action": "ingest"}, "alert"), ({"action": "nope"}, "unknown action"),
                            ({"action": "approve"}, "incident_id"), ({"action": "approve", "incident_id": "INC-X", "approver": "a"}, "not found"),
                            ({"action": "ingest", "alert": {"customer_id": "x"}}, "invalid alert")]:
        r = c.post("/invocations", json=payload)
        assert r.status_code == 200 and needle in str(r.json()), payload
