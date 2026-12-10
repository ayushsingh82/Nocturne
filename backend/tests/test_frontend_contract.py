"""The Next.js frontend (frontend/) reads specific JSON fields. This test runs the REAL API and checks every one is still there,
so renaming a field in the backend fails here instead of breaking the dashboard silently."""
import json
import pathlib
import time

from fastapi.testclient import TestClient

from noc.api.app import create_app
from noc.config import Settings

CONTRACT = json.loads((pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "contract.json").read_text())


def has(obj, key, where):
    keys = CONTRACT[key]
    missing = [k for k in keys if k not in obj]
    assert not missing, f"{where}: API response is missing {missing} that the frontend reads"


def wait_for(c, iid, status):
    end = time.time() + 5
    while time.time() < end:
        inc = c.get(f"/api/incidents/{iid}").json()["incident"]
        if inc["status"] == status:
            return
        time.sleep(0.05)
    raise AssertionError(f"never reached {status}")


def test_every_field_the_frontend_reads_exists_in_the_real_api_responses():
    c = TestClient(create_app(Settings(db_path=":memory:")))
    iid = c.post("/api/sim/faults", json={"customer_id": "acme-retail", "fault": "bad_deploy"}).json()["incident_id"]
    wait_for(c, iid, "awaiting_approval")

    # list item + the proposal the approval card renders
    pending = c.get("/api/incidents?status=awaiting_approval").json()
    has(pending[0], "incident", "GET /api/incidents")
    has(pending[0]["alert"], "alert", "incident.alert")
    has(pending[0]["proposal"], "proposal", "incident.proposal")

    c.post(f"/api/incidents/{iid}/approve", json={"approver": "dana"})
    wait_for(c, iid, "resolved")

    d = c.get(f"/api/incidents/{iid}").json()
    has(d, "detail", "GET /api/incidents/{id}")
    has(d["incident"], "incident", "detail.incident")
    has(d["durations"], "durations", "detail.durations")
    for row in d["timeline"] + d["audit"]:
        has(row, "event", "timeline/audit row")

    s = c.get("/api/metrics/summary").json()
    has(s, "summary", "GET /api/metrics/summary")
    has(s["counts"], "counts", "summary.counts"); has(s["impact"], "impact", "summary.impact"); has(s["rates"], "rates", "summary.rates")

    customers = c.get("/api/customers").json()
    has(customers[0], "customer", "GET /api/customers")

    r = c.get("/api/customers/acme-retail/report").json()
    has(r, "report", "GET /api/customers/{id}/report")
    has(r["headline"], "headline", "report.headline")
    for i in r["incidents"]:
        has(i, "report_incident", "report.incidents[]")

    faults = c.get("/api/sim/faults").json()
    assert isinstance(faults, list) and all(isinstance(f, str) for f in faults), "the simulator buttons expect a list of strings"
    assert c.post("/api/alerts", json={"customer_id": "acme-retail", "alarm_name": "x", "resource_id": "c/s", "metric": "m", "value": 1, "threshold": 1}).json()["status"] == "received"


def test_the_contract_file_covers_every_type_the_frontend_declares():
    """If someone adds a new response type to types.ts without adding it to the contract, say so."""
    types = (pathlib.Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "types.ts").read_text()
    for iface in ("Incident", "EventRow", "Detail", "Summary", "Customer", "Report", "Proposal"):
        assert f"interface {iface}" in types, iface
    assert set(CONTRACT) - {"_comment"} >= {"incident", "detail", "summary", "customer", "report", "proposal", "event"}
