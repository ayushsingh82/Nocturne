#!/usr/bin/env python3
"""Print the Devpost 'Measurable outcome' table from the API, refusing anything that is not real.

  submission_table.py --api http://<alb> --key K [--customer acme-retail] [--hours 168]

Refuses (exit 1) unless ALL of these hold, because the submission must not present estimates as results:
  - the API reports data_source == live (not the simulator)
  - at least --min-incidents resolved incidents exist in the window
  - every customer's manual baseline was MEASURED (recorded with baseline_timer.py), not the configured estimate
--force prints anyway and stamps the output NOT FOR SUBMISSION.
"""
import argparse
import json
import sys
import urllib.request


def get(a, path):
    req = urllib.request.Request(a.api.rstrip("/") + path, headers={"x-api-key": a.key})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def problems(summary, health, min_incidents):
    out = []
    if health.get("data_source") != "live":
        out.append(f"data_source is {health.get('data_source')!r}, not 'live' (simulator results are not real impact)")
    n = summary["counts"]["resolved"]
    if n < min_incidents:
        out.append(f"only {n} resolved incident(s); need at least {min_incidents}")
    for cust, note in (summary["baseline"]["sources"] or {}).items():
        if not note.startswith("measured manually"):
            out.append(f"baseline for {cust} is an estimate ({note}); time a manual fix with scripts/baseline_timer.py")
    if not summary["baseline"]["sources"]:
        out.append("no resolved incidents, so no baseline was used")
    return out


def render(summary):
    s, c = summary, summary["counts"]
    f = lambda v, u: "n/a" if v is None else f"{v:.0f} {u}"
    base = s["baseline"]
    verified = s["rates"]["verified_fix_rate"]
    lines = [
        "| Metric | Manual baseline | With the agent |", "|---|---|---|",
        f"| Mean time to resolve (includes human approval wait) | {f(None if base['mttr_minutes'] is None else base['mttr_minutes'] * 60, 's')} "
        f"({'; '.join(base['sources'].values())}) | {f(s['mttr_seconds']['mean'], 's')} (measured, n={c['resolved']}) |",
        f"| Time the agent needed (excluding approval wait) | n/a | {f(s['agent_time_seconds_mean'], 's')} |",
        f"| Fixes verified as resolved | n/a | {'n/a' if verified is None else f'{verified:.0%}'} of incidents with a verification result |",
        f"| Resolved / escalated / rejected | n/a | {c['resolved']} / {c['escalated']} / {c['rejected']} |",
        f"| SLA compliance | n/a | {'n/a' if s['rates']['sla_compliance'] is None else format(s['rates']['sla_compliance'], '.0%')} |",
    ]
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--api", required=True); p.add_argument("--key", default="")
    p.add_argument("--customer", default=None); p.add_argument("--hours", type=float, default=24 * 7)
    p.add_argument("--min-incidents", type=int, default=3); p.add_argument("--force", action="store_true")
    a = p.parse_args(argv)
    q = f"?hours={a.hours}" + (f"&customer_id={a.customer}" if a.customer else "")
    summary, health = get(a, "/api/metrics/summary" + q), get(a, "/healthz")
    bad = problems(summary, health, a.min_incidents)
    if bad and not a.force:
        print("NOT READY for the submission:", *[f"  - {b}" for b in bad], sep="\n", file=sys.stderr)
        return 1
    print(render(summary))
    if bad:
        print("\nNOT FOR SUBMISSION (--force):", *[f"  - {b}" for b in bad], sep="\n")
    print("\nMTTR includes the human approval wait; the baseline is the mean of manually timed fixes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
