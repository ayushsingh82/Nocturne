#!/usr/bin/env python3
"""Measurement: approve incidents as they arrive and print a Markdown table of real timings.

  measure.py --api http://localhost:8000 --sim --customer acme-retail --runs 3     # simulator, fires the faults itself
  measure.py --api http://<alb> --key K --live --minutes 15                        # live: you inject faults with inject.py

MTTR includes the time this script took to approve (a human would take longer). 'agent' excludes it.
Simulator results are NOT real impact: only live AWS runs plus manually timed baselines count.
Record each manual timing with:  measure.py --api ... --baseline acme-retail:memory_leak:38   (minutes)
"""
import argparse
import json
import statistics
import time
import urllib.request


def call(a, method, path, body=None):
    req = urllib.request.Request(a.api.rstrip("/") + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"content-type": "application/json", "x-api-key": a.key})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--api", required=True); p.add_argument("--key", default="")
    p.add_argument("--sim", action="store_true"); p.add_argument("--live", action="store_true")
    p.add_argument("--customer", default="acme-retail"); p.add_argument("--runs", type=int, default=3)
    p.add_argument("--minutes", type=float, default=15); p.add_argument("--baseline", default="")
    a = p.parse_args()

    if a.baseline:
        cust, fault, mins = a.baseline.split(":")
        print(call(a, "POST", "/api/baselines", {"customer_id": cust, "fault": fault, "minutes": float(mins)})); return

    seen, done, t0 = set(), [], time.time()
    if a.sim:
        for fault in ("memory_leak", "traffic_spike", "bad_deploy"):
            for i in range(a.runs):
                call(a, "POST", "/api/sim/faults", {"customer_id": a.customer, "resource_id": f"{fault}-{i}", "fault": fault})
    deadline = time.time() + (60 if a.sim else a.minutes * 60)
    while time.time() < deadline:
        for inc in call(a, "GET", "/api/incidents?limit=200"):
            if inc["id"] in seen or (a.live and inc["detected_at"] < time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t0 - 5))):
                continue
            if inc["status"] == "awaiting_approval":
                call(a, "POST", f"/api/incidents/{inc['id']}/approve", {"approver": "measure-script"})
            elif inc["status"] in ("resolved", "escalated", "rejected"):
                seen.add(inc["id"]); done.append(call(a, "GET", f"/api/incidents/{inc['id']}"))
        if a.sim and len(done) >= 3 * a.runs:
            break
        time.sleep(3)

    print("| Incident | Cause | Action | Status | MTTR (s) | Agent time (s) | Approval wait (s) |\n|---|---|---|---|---|---|---|")
    f = lambda v: "-" if v is None else f"{v:.1f}"
    for d in done:
        i, du = d["incident"], d["durations"]
        print(f"| {i['id']} | {i['root_cause']} | {(i['proposal'] or {}).get('action')} | {i['status']} | "
              f"{f(du['mttr_seconds'])} | {f(du['agent_time_seconds'])} | {f(du['approval_wait_seconds'])} |")
    ok = [d["durations"]["mttr_seconds"] for d in done if d["incident"]["status"] == "resolved"]
    if ok:
        print(f"\nresolved {len(ok)}/{len(done)}; MTTR mean {statistics.mean(ok):.1f}s, median {statistics.median(ok):.1f}s")
    print("data_source:", call(a, "GET", "/healthz").get("data_source"))


if __name__ == "__main__":
    main()
