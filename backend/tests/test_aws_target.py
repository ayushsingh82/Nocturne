"""AwsTarget against the moto AWS emulator. Proves the API calls, parsing and logic are right;
it does NOT prove behaviour against real AWS (IAM, real metric latency, real ECS rollouts)."""
from datetime import datetime, timedelta, timezone

import boto3
import pytest
from moto import mock_aws

from noc.config import Settings
from noc.models import ActionType, Alert, Customer, Status
from noc.seed import seed_customers
from noc.store import Store
from noc.targets.aws import AwsTarget, RoleSessions, TargetError, parse_resource
from noc.workflow import Workflow

CL, SVC, RES = "prod", "orders", "prod/orders"


@pytest.fixture(autouse=True)
def fake_creds(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def aws():
    with mock_aws():
        ecs, cw = boto3.client("ecs"), boto3.client("cloudwatch")
        ecs.create_cluster(clusterName=CL)
        for _ in range(3):  # revisions 1, 2, 3
            ecs.register_task_definition(family=SVC, containerDefinitions=[{"name": "a", "image": "x", "memory": 128}])
        ecs.create_service(cluster=CL, serviceName=SVC, taskDefinition=f"{SVC}:3", desiredCount=2)
        settings = Settings(db_path=":memory:", target="aws", verify_timeout_s=3, verify_poll_s=1, max_tasks=6)
        customers = {"acme-retail": Customer(id="acme-retail", name="Acme")}
        sleeps: list[float] = []
        target = AwsTarget(settings, customers.get, sleep=sleeps.append)
        yield type("A", (), {"ecs": ecs, "cw": cw, "t": target, "settings": settings, "sleeps": sleeps})


def put(cw, ns, name, value, dims):
    cw.put_metric_data(Namespace=ns, MetricData=[{"MetricName": name, "Value": value,
                       "Dimensions": [{"Name": k, "Value": v} for k, v in dims]}])


def test_parse_resource_rejects_unsafe_ids():
    assert parse_resource("prod/orders") == ("prod", "orders")
    for bad in ("orders", "a/b/c", "../x", "prod/orders;rm -rf", "", "prod/ord ers"):
        with pytest.raises(TargetError):
            parse_resource(bad)


def test_get_metrics_reads_ecs_and_app_namespaces(aws):
    put(aws.cw, "AWS/ECS", "MemoryUtilization", 96.0, [("ClusterName", CL), ("ServiceName", SVC)])
    put(aws.cw, "AWS/ECS", "CPUUtilization", 41.0, [("ClusterName", CL), ("ServiceName", SVC)])
    put(aws.cw, "NOC/App", "5xxErrorRate", 18.0, [("ServiceName", SVC)])
    m = aws.t.get_metrics("acme-retail", RES)
    assert m == {"CPUUtilization": 41.0, "MemoryUtilization": 96.0, "5xxErrorRate": 18.0}   # RequestCount absent -> omitted, not invented


def test_get_logs_and_missing_log_group(aws):
    assert "no log group" in aws.t.get_logs("acme-retail", RES)[0]
    logs = boto3.client("logs")
    logs.create_log_group(logGroupName=f"/ecs/{SVC}"); logs.create_log_stream(logGroupName=f"/ecs/{SVC}", logStreamName="s")
    now = int(datetime.now(timezone.utc).timestamp() * 1000)
    logs.put_log_events(logGroupName=f"/ecs/{SVC}", logStreamName="s",
                        logEvents=[{"timestamp": now, "message": "ERROR NullPointerException\n"},
                                   {"timestamp": now + 1, "message": '{"_aws": {"Timestamp": 1}, "ServiceName": "orders"}'}])
    assert aws.t.get_logs("acme-retail", RES) == ["ERROR NullPointerException"]


def test_recent_deployments_reports_current_and_previous_revision(aws):
    d = aws.t.get_recent_deployments("acme-retail", RES)[0]
    assert d["version"] == "orders:3" and d["previous_version"] == "orders:2" and d["minutes_ago"] < 5


def test_restart_scale_and_ceiling(aws):
    assert "forced a new deployment" in aws.t.apply_action("acme-retail", RES, ActionType.RESTART_SERVICE)
    assert "2 -> 4" in aws.t.apply_action("acme-retail", RES, ActionType.SCALE_OUT)
    assert "4 -> 6" in aws.t.apply_action("acme-retail", RES, ActionType.SCALE_OUT)      # capped at max_tasks=6
    assert "ceiling" in aws.t.apply_action("acme-retail", RES, ActionType.SCALE_OUT)
    assert aws.ecs.describe_services(cluster=CL, services=[SVC])["services"][0]["desiredCount"] == 6


def test_rollback_moves_to_previous_revision(aws):
    msg = aws.t.apply_action("acme-retail", RES, ActionType.ROLLBACK_DEPLOYMENT)
    assert "orders:3 -> orders:2" in msg
    svc = aws.ecs.describe_services(cluster=CL, services=[SVC])["services"][0]
    # moto updates the service's task definition but, unlike real ECS, does not create a new PRIMARY deployment
    assert svc["taskDefinition"].endswith("orders:2")


def test_escalate_is_never_executable_and_unknown_customer_rejected(aws):
    with pytest.raises(TargetError):
        aws.t.apply_action("acme-retail", RES, ActionType.ESCALATE)
    with pytest.raises(TargetError):
        aws.t.get_metrics("ghost", RES)


def alarm(cw, name, state):
    cw.put_metric_alarm(AlarmName=name, MetricName="m", Namespace="n", Statistic="Average", Period=60,
                        EvaluationPeriods=1, Threshold=1, ComparisonOperator="GreaterThanThreshold")
    cw.set_alarm_state(AlarmName=name, StateValue=state, StateReason="test")


def test_alarm_state_polls_until_clear_then_times_out(aws):
    alarm(aws.cw, "noc-orders-5xx", "ALARM")
    polls = []
    def clear_after_two(s):  # the alarm recovers while we wait
        polls.append(s)
        if len(polls) == 2:
            aws.cw.set_alarm_state(AlarmName="noc-orders-5xx", StateValue="OK", StateReason="recovered")
    aws.t._sleep = clear_after_two
    assert aws.t.alarm_state("acme-retail", RES) == "OK" and len(polls) == 2

    aws.cw.set_alarm_state(AlarmName="noc-orders-5xx", StateValue="ALARM", StateReason="again")
    aws.t._sleep = lambda s: __import__("time").sleep(1.1)      # let the 3s verify timeout elapse
    assert aws.t.alarm_state("acme-retail", RES) == "ALARM"


def test_alarm_state_errors_when_no_alarms_exist(aws):
    with pytest.raises(TargetError, match="cannot verify"):
        aws.t.alarm_state("acme-retail", RES)


def test_role_sessions_pass_external_id_and_cache():
    calls = []
    class FakeSTS:
        def assume_role(self, **kw):
            calls.append(kw)
            return {"Credentials": {"AccessKeyId": "A", "SecretAccessKey": "S", "SessionToken": "T",
                                    "Expiration": datetime.now(timezone.utc) + timedelta(hours=1)}}
    rs = RoleSessions(FakeSTS())
    rs.session("arn:aws:iam::111122223333:role/noc-read", "ext-123", "us-east-1", "r-acme")
    rs.session("arn:aws:iam::111122223333:role/noc-read", "ext-123", "us-east-1", "r-acme")
    assert len(calls) == 1 and calls[0]["ExternalId"] == "ext-123" and calls[0]["DurationSeconds"] == 3600
    assert rs.session("", "", "us-east-1", "x").region_name == "us-east-1"      # no role -> ambient credentials


def test_end_to_end_workflow_on_aws_target(aws):
    store = Store(":memory:"); seed_customers(store)
    target = AwsTarget(aws.settings, store.get_customer, sleep=lambda s: aws.cw.set_alarm_state(
        AlarmName="noc-orders-5xx", StateValue="OK", StateReason="rollback worked"))
    alarm(aws.cw, "noc-orders-5xx", "ALARM")
    put(aws.cw, "NOC/App", "5xxErrorRate", 18.0, [("ServiceName", SVC)])
    wf = Workflow(aws.settings, store, target)
    inc = wf.ingest(Alert(customer_id="acme-retail", alarm_name="High5xxErrorRate", resource_id=RES,
                          metric="5xxErrorRate", value=18, threshold=5))
    inc = wf.run(inc.id)
    assert inc.status == Status.AWAITING_APPROVAL and inc.proposal.action == ActionType.ROLLBACK_DEPLOYMENT
    inc = wf.approve(inc.id, "alice")
    assert inc.status == Status.RESOLVED and inc.verified is True
    assert "orders:3 -> orders:2" in inc.action_result
