import importlib.util
import os
import pathlib

import boto3
from fastapi.testclient import TestClient
from moto import mock_aws

from noc.api.app import create_app
from noc.config import Settings

ROOT = pathlib.Path(__file__).resolve().parents[2] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"{name}.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def fake_env(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x"); monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


def test_preflight_credentials_and_bootstrap_checks(monkeypatch):
    pf = load("preflight"); fake_env(monkeypatch)
    with mock_aws():
        ok, detail, _ = pf.check_credentials("us-east-1"); assert ok and "account" in detail
        ok, detail, fix = pf.check_bootstrap("us-east-1"); assert not ok and "bootstrap" in fix
        boto3.client("ssm", region_name="us-east-1").put_parameter(Name="/cdk-bootstrap/hnb659fds/version", Value="21", Type="String")
        ok, detail, _ = pf.check_bootstrap("us-east-1"); assert ok and "21" in detail


def test_preflight_without_credentials_gives_an_actionable_fix(monkeypatch):
    pf = load("preflight")
    for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_PROFILE"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", os.devnull); monkeypatch.setenv("AWS_CONFIG_FILE", os.devnull)
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    rows = pf.run("us-east-1", "")
    assert rows[0][0] == "AWS credentials" and rows[0][1] is False and "aws configure" in rows[0][3]
    assert rows[1][2] == "skipped" and rows[2][2] == "skipped"


def test_smoke_passes_on_a_healthy_local_stack_and_rejects_the_proposal():
    sm = load("smoke_aws")
    client = TestClient(create_app(Settings(db_path=":memory:")))

    def call(method, path, body=None):
        r = client.request(method, path, json=body); r.raise_for_status(); return r.json()
    client.put("/api/customers/acme-retail", json={"id": "acme-retail", "name": "Acme", "read_role_arn": "arn:r", "write_role_arn": "arn:w"})
    # the simulator resource has no real tools, so use a simulated fault first so the investigator has data
    client.app.state.wf.target.inject("acme-retail", "orders", "memory_leak")
    res = {n: (ok, d) for n, ok, d in sm.smoke(call, "acme-retail", "orders")}
    assert res["API reachable"][0] and res["customer registered with roles"][0]
    assert res["pipeline reached a decision point"][0] and res["read-only role returned real data (metrics, logs, deployments)"][0]
    assert res["rejected cleanly (nothing executed)"][0] and client.app.state.wf.target.actions_log == []
    # and it correctly FAILS the checks that matter on a simulated, non-bedrock stack
    assert not res["live data source"][0] and not res["Bedrock mode"][0]
