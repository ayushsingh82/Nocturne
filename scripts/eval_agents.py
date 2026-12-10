#!/usr/bin/env python3
"""Scores the agents on labelled scenarios, including misleading ones. Stops at the proposal: nothing executes.

  python scripts/eval_agents.py                    # offline rules (validates the rules only; expected to pass)
  NOC_AGENT_MODE=bedrock python scripts/eval_agents.py --mode bedrock   # the real test, needs AWS credentials + model

Run from the backend venv. A scenario passes when the incident ends with the expected FIX (category is shown for
information). In bedrock mode a failure is information about the model/prompt, not necessarily a bug.
"""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "backend" / "src"))

from noc.config import Settings  # noqa: E402
from noc.models import ActionType, Alert  # noqa: E402
from noc.seed import seed_customers  # noqa: E402
from noc.store import Store  # noqa: E402
from noc.targets.simulated import FAULTS, SimulatedTarget  # noqa: E402
from noc.workflow import Workflow  # noqa: E402

FAULTS.setdefault("old_5xx", {  # 5xx errors, but the last deploy is days old and logs show nothing specific
    "alarm": "High5xxErrorRate", "metric": "5xxErrorRate", "value": 9.0, "threshold": 5.0, "fix": ActionType.ESCALATE,
    "metrics": {"MemoryUtilization": 50.0, "CPUUtilization": 45.0, "5xxErrorRate": 9.0, "RequestCount": 1000},
    "logs": ["WARN  upstream dependency slow", "ERROR 502 from payments-gateway", "INFO  retrying"], "deploy_minutes_ago": 3 * 24 * 60})


class RecentDeployTarget(SimulatedTarget):
    """Misleading: a deployment happened minutes ago, but the real problem is a memory leak."""
    def get_recent_deployments(self, customer_id, resource_id):
        return [{"version": "v9.1.0", "minutes_ago": 12, "previous_version": "v9.0.9"}]


SCENARIOS = [  # (name, target class, fault, expected fix)
    ("memory leak", SimulatedTarget, "memory_leak", ActionType.RESTART_SERVICE),
    ("traffic spike", SimulatedTarget, "traffic_spike", ActionType.SCALE_OUT),
    ("bad deployment", SimulatedTarget, "bad_deploy", ActionType.ROLLBACK_DEPLOYMENT),
    ("memory leak right after an unrelated deploy (misleading)", RecentDeployTarget, "memory_leak", ActionType.RESTART_SERVICE),
    ("5xx with a days-old deploy and no clear cause (should be cautious)", SimulatedTarget, "old_5xx", ActionType.ESCALATE),
    ("unknown signal on a healthy resource (should escalate)", SimulatedTarget, None, ActionType.ESCALATE),
]


def run_eval(mode: str = "offline") -> list[dict]:
    rows = []
    for name, target_cls, fault, expected in SCENARIOS:
        store = Store(":memory:"); seed_customers(store); target = target_cls()
        wf = Workflow(Settings(db_path=":memory:", agent_mode=mode), store, target)
        alert = (target.inject("acme-retail", "orders", fault) if fault else
                 Alert(customer_id="acme-retail", alarm_name="DiskQueueDepth", resource_id="orders", metric="DiskQueue", value=9, threshold=5))
        inc = wf.run(wf.ingest(alert).id)
        got = inc.proposal.action if inc.proposal else None
        errors = [e.summary for e in store.list_events(inc.id) if e.kind.value == "error"]
        rows.append({"scenario": name, "expected": expected.value, "got": got.value if got else "-", "category": inc.category,
                     "confidence": inc.confidence, "passed": got == expected, "fell_back": bool(errors), "executed": bool(target.actions_log)})
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--mode", default="offline", choices=["offline", "bedrock"])
    rows = run_eval(ap.parse_args().mode)
    print("| Scenario | Expected fix | Got | Category | Conf. | Result |\n|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['scenario']} | {r['expected']} | {r['got']} | {r['category']} | {r['confidence']:.2f} | "
              f"{'PASS' if r['passed'] else 'FAIL'}{' (model call failed, rules used)' if r['fell_back'] else ''} |")
    print(f"\n{sum(r['passed'] for r in rows)}/{len(rows)} passed; nothing was executed: {not any(r['executed'] for r in rows)}")
    if rows and any(r["fell_back"] for r in rows):
        print("NOTE: some steps fell back to rules, so those results do not reflect the model.")
