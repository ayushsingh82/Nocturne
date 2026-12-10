import time

from fastapi.testclient import TestClient

from noc.api.app import create_app
from noc.config import Settings


def wait_for(client, incident_id, status, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        inc = client.get(f"/api/incidents/{incident_id}").json()["incident"]
        if inc["status"] == status:
            return inc
        time.sleep(0.05)
    raise AssertionError(f"incident never reached {status}")


def test_full_flow_over_http():
    c = TestClient(create_app(Settings(db_path=":memory:")))
    assert c.get("/healthz").json()["agent_mode"] == "offline"
    r = c.post("/api/sim/faults", json={"customer_id": "acme-retail", "fault": "bad_deploy"})
    assert r.status_code == 202
    iid = r.json()["incident_id"]
    inc = wait_for(c, iid, "awaiting_approval")
    assert inc["proposal"]["action"] == "rollback_deployment"

    r = c.post(f"/api/incidents/{iid}/approve", json={"approver": "dana"})
    assert r.status_code == 202 and r.json()["status"] == "executing"
    assert c.post(f"/api/incidents/{iid}/approve", json={"approver": "dana"}).status_code == 409   # already claimed
    wait_for(c, iid, "resolved")

    assert c.get("/api/metrics/summary").json()["counts"]["resolved"] == 1
    assert c.get("/api/customers/acme-retail/report").json()["headline"]["incidents_handled"] == 1
    assert len(c.get("/api/events").json()) > 5
    assert c.get(f"/api/incidents/{iid}").json()["audit"]


def test_errors_and_validation():
    c = TestClient(create_app(Settings(db_path=":memory:")))
    assert c.post("/api/sim/faults", json={"customer_id": "ghost", "fault": "bad_deploy"}).status_code == 404
    assert c.post("/api/sim/faults", json={"customer_id": "acme-retail", "fault": "nope"}).status_code == 400
    assert c.get("/api/incidents/INC-NOPE").status_code == 404
    assert c.post("/api/incidents/INC-NOPE/approve", json={"approver": "x"}).status_code == 404
    assert c.get("/api/customers/nope/report").status_code == 404


def test_api_key_enforced_when_configured(monkeypatch):
    monkeypatch.setenv("NOC_API_KEY", "secret")
    c = TestClient(create_app(Settings(db_path=":memory:")))
    assert c.get("/api/customers").status_code == 401
    assert c.get("/api/customers", headers={"X-API-Key": "secret"}).status_code == 200
    assert c.get("/healthz").status_code == 200          # health check must work without a key


def test_data_source_is_labelled_simulated():
    c = TestClient(create_app(Settings(db_path=":memory:")))
    assert c.get("/api/metrics/summary").json()["data_source"] == "simulated"
    assert c.get("/api/customers/acme-retail/report").json()["data_source"] == "simulated"


def test_dashboard_ui_is_served_and_renders_untrusted_text_safely():
    c = TestClient(create_app(Settings(db_path=":memory:")))
    r = c.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/ui/"
    page = c.get("/ui/")
    assert page.status_code == 200 and "AI NOC Agent" in page.text
    # the page is split into assets: every one of them must be served, and none may use an HTML-injecting API
    assets = ["styles.css", "icons.js", "content.js", "app.js"]
    for name in assets:
        assert f'"{name}"' in page.text, f"index.html must reference {name}"
    for name in ["index.html", *assets]:
        body = c.get("/ui/" + ("" if name == "index.html" else name))
        assert body.status_code == 200, name
        for banned in ("innerHTML", "outerHTML", "document.write", "insertAdjacentHTML", "eval("):
            assert banned not in body.text, f"{name} uses {banned}: untrusted log text must never be parsed as HTML"
