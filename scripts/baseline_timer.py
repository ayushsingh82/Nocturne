#!/usr/bin/env python3
"""Stopwatch for the MANUAL baseline: time yourself fixing the same fault by hand, then record it.

  python scripts/baseline_timer.py --api http://<alb> --key K --customer acme-retail --fault memory_leak

Start the clock when the alarm fires (as an on-call engineer would see it), do the fix by hand using only the
console/CLI and the logs, stop when the alarm clears. Do it 2 to 3 times per fault: the NOC averages them and
uses that mean as the baseline instead of the configured default (see analytics.py). Be honest: a baseline you
inflate makes your results meaningless.
"""
import argparse
import json
import time
import urllib.request


def record(call, customer, fault, minutes, note=""):
    return call("POST", "/api/baselines", {"customer_id": customer, "fault": fault, "minutes": round(minutes, 2), "note": note})


def stopwatch(read=input, now=time.monotonic, out=print):
    read("Press Enter when the alarm fires (starts the clock)... ")
    t0 = now()
    read("Press Enter when the alarm has cleared and the service is verified healthy... ")
    minutes = (now() - t0) / 60
    out(f"manual resolution time: {minutes:.2f} min")
    return minutes


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--api", required=True); p.add_argument("--key", default="")
    p.add_argument("--customer", required=True); p.add_argument("--fault", required=True); p.add_argument("--note", default="")
    a = p.parse_args()

    def call(method, path, body=None):
        req = urllib.request.Request(a.api.rstrip("/") + path, method=method, data=json.dumps(body).encode(),
                                     headers={"content-type": "application/json", "x-api-key": a.key})
        return json.loads(urllib.request.urlopen(req, timeout=15).read())
    print("recorded:", record(call, a.customer, a.fault, stopwatch(), a.note))
