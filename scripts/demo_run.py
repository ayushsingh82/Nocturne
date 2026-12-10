#!/usr/bin/env python3
"""Walks one incident through the demo, pausing at each beat so you can narrate and record. Changes nothing itself
except what the demo is meant to change (it injects a fault and approves the fix you choose to approve).

  Simulator:  python scripts/demo_run.py --api http://localhost:8000 --customer acme-retail --fault bad_deploy
  Live AWS:   python scripts/demo_run.py --api http://<alb> --key K --customer acme-retail --live
              (then, in ANOTHER terminal, run scripts/inject.py for the fault when prompted)
"""
import argparse
import json
import time
import urllib.request


def make_caller(api, key):
    def call(method, path, body=None):
        req = urllib.request.Request(api.rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"content-type": "application/json", "x-api-key": key})
        return json.loads(urllib.request.urlopen(req, timeout=30).read() or b"null")
    return call


def wait_for(call, iid, statuses, timeout=600, poll=2):
    end = time.time() + timeout
    while time.time() < end:
        d = call("GET", f"/api/incidents/{iid}")
        if d["incident"]["status"] in statuses:
            return d
        time.sleep(poll)
    raise TimeoutError(f"{iid} did not reach {statuses}")


def run(call, customer, fault, live, pause=input, say=print):
    h = call("GET", "/healthz")
    say(f"data source: {h.get('data_source')}  (do NOT present simulated numbers as impact)")
    before = {i["id"] for i in call("GET", "/api/incidents?limit=500")}
    pause("\n[1/5] THE PROBLEM. Say the manual baseline you measured. Press Enter to cause the fault... ")
    if live:
        say("Run scripts/inject.py in another terminal now; waiting for the alarm to reach the NOC...")
        iid = None
        while not iid:
            new = [i for i in call("GET", "/api/incidents?limit=50") if i["id"] not in before]
            iid = new[0]["id"] if new else None
            time.sleep(2)
    else:
        iid = call("POST", "/api/sim/faults", {"customer_id": customer, "resource_id": f"demo-{int(time.time()) % 10000}", "fault": fault})["incident_id"]
    d = wait_for(call, iid, {"awaiting_approval", "escalated", "resolved"})
    i = d["incident"]
    say(f"\n[2/5] AGENTS. incident {iid}: severity {i['severity']}, cause: {i['root_cause']} (confidence {i['confidence']})")
    for e in i["evidence"]:
        say(f"   evidence: {e}")
    if i["memory_hit_id"]:
        say(f"   memory: recognised similar incident {i['memory_hit_id']}")
    p = i.get("proposal")
    say(f"   proposed: {p['action'] if p else 'none'}; risk: {p['risk'] if p else '-'}")
    say("   Say: the agents cannot execute anything; only the workflow can, after approval.")
    if i["status"] != "awaiting_approval":
        say(f"   status is {i['status']}: nothing to approve.")
        return d
    pause("\n[3/5] APPROVAL. Press Enter to approve as a human... ")
    call("POST", f"/api/incidents/{iid}/approve", {"approver": "demo-engineer"})
    d = wait_for(call, iid, {"resolved", "escalated"}, timeout=600)
    du = d["durations"]
    say(f"\n[4/5] FIX + VERIFY. status {d['incident']['status']}, verified {d['incident']['verified']}; result: {d['incident']['action_result']}")
    say(f"   MTTR {du['mttr_seconds']:.1f}s = agent time {du['agent_time_seconds']:.1f}s + approval wait {du['approval_wait_seconds']:.1f}s")
    say("\n[5/5] AUDIT TRAIL:")
    for e in d["audit"]:
        say(f"   {e['actor']:<22} {e['kind']:<14} {e['summary'][:90]}")
    return d


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True); ap.add_argument("--key", default=""); ap.add_argument("--customer", default="acme-retail")
    ap.add_argument("--fault", default="bad_deploy"); ap.add_argument("--live", action="store_true")
    a = ap.parse_args()
    run(make_caller(a.api, a.key), a.customer, a.fault, a.live)
