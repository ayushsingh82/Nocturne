import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def test_stopwatch_measures_minutes_and_records_a_baseline():
    bt = load("baseline_timer")
    clock = iter([100.0, 100.0 + 12 * 60 + 30])        # 12.5 minutes
    mins = bt.stopwatch(read=lambda _: "", now=lambda: next(clock), out=lambda *_: None)
    assert mins == 12.5
    sent = {}
    bt.record(lambda m, p, b: sent.update(method=m, path=p, body=b) or {"ok": 1}, "acme-retail", "memory_leak", mins, "by hand")
    assert sent["path"] == "/api/baselines" and sent["body"]["minutes"] == 12.5 and sent["body"]["fault"] == "memory_leak"


def test_agent_eval_offline_passes_and_never_executes_anything():
    ev = load("eval_agents")
    rows = ev.run_eval("offline")
    assert len(rows) == 6
    failed = [r["scenario"] for r in rows if not r["passed"]]
    assert not failed, failed
    assert not any(r["executed"] for r in rows), "the eval stops at the proposal"
    byname = {r["scenario"]: r for r in rows}
    assert byname["memory leak right after an unrelated deploy (misleading)"]["got"] == "restart_service"   # not rollback
    assert byname["unknown signal on a healthy resource (should escalate)"]["got"] == "escalate"


def test_demo_runner_walks_a_simulated_incident_to_resolved():
    from fastapi.testclient import TestClient
    from noc.api.app import create_app
    from noc.config import Settings
    dr = load("demo_run")
    client = TestClient(create_app(Settings(db_path=":memory:")))

    def call(method, path, body=None):
        r = client.request(method, path, json=body); r.raise_for_status(); return r.json()
    lines = []
    d = dr.run(call, "acme-retail", "memory_leak", live=False, pause=lambda _: "", say=lines.append)
    assert d["incident"]["status"] == "resolved" and d["incident"]["verified"] is True
    text = "\n".join(lines)
    assert "[5/5] AUDIT TRAIL" in text and "human:demo-engineer" in text and "simulated" in text


class FakeCfn:
    """Same response shape as boto3 cloudformation.describe_stacks (two pages, to exercise pagination)."""
    class meta:
        region_name = "us-east-1"

    def __init__(self, stacks):
        self.pages = [{"Stacks": stacks[:1]}, {"Stacks": stacks[1:]}]

    def get_paginator(self, name):
        assert name == "describe_stacks"
        pages = self.pages

        class P:
            def paginate(self):
                return iter(pages)
        return P()


def stack(name, **outs):
    return {"StackName": name, "Outputs": [{"OutputKey": k, "OutputValue": v} for k, v in outs.items()]}


def load_rfs(name):
    spec = importlib.util.spec_from_file_location(name, pathlib.Path(__file__).resolve().parents[2] / "scripts" / "register_from_stacks.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def test_register_from_stacks_reads_outputs_and_secret(monkeypatch):
    import boto3
    from moto import mock_aws
    rfs = load_rfs("rfs")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x"); monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        sm = boto3.client("secretsmanager")
        arn = sm.create_secret(Name="k", SecretString="s3cret")["ARN"]
        cfn = FakeCfn([stack("Unrelated", ReadRoleArn="x"),
                       stack("NocMsp", ApiUrl="http://api.example", ApiKeySecretArn=arn),
                       stack("NocCustomer-acme-retail", ReadRoleArn="arn:r", WriteRoleArn="arn:w", ExternalId="ext-1")])
        msp, customers = rfs.collect(cfn)
        assert msp["ApiUrl"] == "http://api.example" and list(customers) == ["acme-retail"], "found across pages, unrelated stack ignored"
        assert rfs.api_key(msp, sm, "") == "s3cret" and rfs.api_key(msp, sm, "given") == "given"
        b = rfs.body("acme-retail", customers["acme-retail"], "us-east-1")
        assert b["name"] == "Acme Retail" and b["read_role_arn"] == "arn:r" and b["external_id"] == "ext-1"


def test_register_from_stacks_refuses_bad_deployments():
    import pytest
    rfs = load_rfs("rfs2")
    with pytest.raises(SystemExit, match="NocMsp not found"):
        rfs.collect(FakeCfn([stack("Other"), stack("Other2")]))
    with pytest.raises(SystemExit, match="missing outputs"):
        rfs.body("acme", {"ReadRoleArn": "r"}, "us-east-1")
    assert rfs.api_key({"ApiUrl": "u"}, None, "") == "", "plaintext-key deployment: caller must pass --key"
