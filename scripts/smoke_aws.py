#!/usr/bin/env python3
"""Post-deploy smoke test. Sends a synthetic alert through the DEPLOYED system, then REJECTS the proposal, so it
proves the cross-account roles, alarms' resource wiring and the model work WITHOUT changing anything.

  python scripts/smoke_aws.py --api http://<alb> --key <api-key> --customer acme-retail --resource acme-retail/acme-retail-orders
  python scripts/smoke_aws.py --check-model          # also: one direct Bedrock structured-output call with local credentials

PASS means the data path works. It does not judge the quality of the agents' reasoning.
"""
import argparse
import json
import sys
import time
import urllib.request


def make_caller(api, key):
    def call(method, path, body=None):
        req = urllib.request.Request(api.rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"content-type": "application/json", "x-api-key": key})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"null")
    return call


def smoke(call, customer, resource, wait_s=60):
    res = []
    add = lambda name, ok, detail="": res.append((name, bool(ok), detail))
    h = call("GET", "/healthz")
    add("API reachable", h.get("ok"), str(h))
    add("live data source", h.get("data_source") == "live", f"data_source={h.get('data_source')} (simulated means NOC_TARGET is not 'aws')")
    add("Bedrock mode", h.get("agent_mode") == "bedrock", f"agent_mode={h.get('agent_mode')}")
    c = next((x for x in call("GET", "/api/customers") if x["id"] == customer), None)
    add("customer registered with roles", c and c["read_role_arn"] and c["write_role_arn"], "run scripts/register_customer.py" if not c or not c["read_role_arn"] else "")
    if not c:
        return res
    alert = {"customer_id": customer, "alarm_name": "noc-smoke-test", "resource_id": resource, "metric": "MemoryUtilization", "value": 90, "threshold": 85}
    iid = call("POST", "/api/alerts", alert)["incident_id"]
    end, inc = time.time() + wait_s, None
    while time.time() < end:
        inc = call("GET", f"/api/incidents/{iid}")
        if inc["incident"]["status"] in ("awaiting_approval", "escalated", "resolved"):
            break
        time.sleep(2)
    st = inc["incident"]["status"]
    add("pipeline reached a decision point", st in ("awaiting_approval", "escalated"), f"status={st}")
    tools = [e for e in inc["timeline"] if e["kind"] == "tool_call" and "tool" in e["data"]]
    bad = [e for e in tools if not e["data"].get("result")]
    add("read-only role returned real data (metrics, logs, deployments)", tools and not bad,
        f"{len(tools)} tool calls, {len(bad)} empty; first: {tools[0]['summary'] if tools else 'none'}")
    errors = [e for e in inc["timeline"] if e["kind"] == "error"]
    add("no errors recorded (a bedrock error means it fell back to rules)", not errors, "; ".join(e["summary"][:120] for e in errors))
    add("a fix was proposed", inc["incident"].get("proposal"), (inc["incident"].get("proposal") or {}).get("action", ""))
    if st == "awaiting_approval":
        call("POST", f"/api/incidents/{iid}/reject", {"approver": "smoke-test", "reason": "smoke test, no change wanted"})
        add("rejected cleanly (nothing executed)", call("GET", f"/api/incidents/{iid}")["incident"]["status"] == "rejected")
    return res


def check_model():
    import os
    from pydantic import BaseModel
    from strands import Agent
    from strands.models import BedrockModel

    class Out(BaseModel):
        severity: str
        category: str
    mid = os.getenv("NOC_MODEL_ID", "us.anthropic.claude-sonnet-4-5-20250929-v1:0")
    try:
        r = Agent(model=BedrockModel(model_id=mid, region_name=os.getenv("AWS_REGION", "us-east-1")), callback_handler=None)(
            "Alert: MemoryUtilization 96 (threshold 85). Give severity and category.", structured_output_model=Out)
        return [("direct Bedrock structured-output call", r.structured_output is not None, f"{mid} -> {r.structured_output}")]
    except Exception as e:  # noqa: BLE001
        return [("direct Bedrock structured-output call", False, f"{mid}: {type(e).__name__}: {str(e)[:200]}")]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--api"); p.add_argument("--key", default=""); p.add_argument("--customer", default="acme-retail")
    p.add_argument("--resource", default="acme-retail/acme-retail-orders"); p.add_argument("--check-model", action="store_true")
    a = p.parse_args()
    results = []
    if a.api:
        results += smoke(make_caller(a.api, a.key), a.customer, a.resource)
    if a.check_model:
        results += check_model()
    if not results:
        sys.exit("give --api and/or --check-model")
    for n, ok, d in results:
        print(f"{'PASS' if ok else 'FAIL'}  {n}" + (f"  [{d}]" if d else ""))
    sys.exit(0 if all(ok for _, ok, _ in results) else 1)
