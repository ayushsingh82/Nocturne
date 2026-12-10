"""AWS-backed Target: CloudWatch + CloudWatch Logs + ECS, reached through cross-account roles.

Resource id convention:  "<ecs-cluster>/<ecs-service>"   e.g. "prod/orders-service"
Conventions the customer environment must follow (the sample app / onboarding stack provides them):
  * metrics   AWS/ECS CPUUtilization + MemoryUtilization (ClusterName, ServiceName);
              NOC/App 5xxErrorRate + RequestCount (ServiceName)
  * logs      CloudWatch log group "/ecs/<service>"
  * alarms    names starting with "noc-<service>-"
Reads use customer.read_role_arn; writes use customer.write_role_arn (both optional: with no role
configured, the ambient credentials are used, which is how a single-account demo runs).
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable

import boto3

from ..config import Settings
from ..models import ActionType, Customer

_SAFE = re.compile(r"^[A-Za-z0-9_\-]{1,255}$")


class TargetError(RuntimeError):
    pass


def parse_resource(resource_id: str) -> tuple[str, str]:
    parts = resource_id.split("/")
    if len(parts) != 2 or not all(_SAFE.match(p) for p in parts):
        raise TargetError(f"resource id must look like 'cluster/service', got '{resource_id}'")
    return parts[0], parts[1]


def _revision(arn: str) -> int:
    return int(arn.rsplit(":", 1)[1])


class RoleSessions:
    """Assume customer roles via STS (with ExternalId) and cache the sessions until shortly before expiry."""

    def __init__(self, sts_client=None):
        self._sts = sts_client
        self._cache: dict[tuple[str, str], tuple[boto3.session.Session, datetime]] = {}
        self._lock = threading.Lock()

    def session(self, role_arn: str, external_id: str, region: str, name: str) -> boto3.session.Session:
        if not role_arn:
            return boto3.session.Session(region_name=region)  # ambient credentials (single-account demo)
        key = (role_arn, region)
        now = datetime.now(timezone.utc)
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[1] - now > timedelta(minutes=5):
                return hit[0]
            sts = self._sts or boto3.client("sts", region_name=region)
            kwargs = {"RoleArn": role_arn, "RoleSessionName": f"noc-{name}"[:64], "DurationSeconds": 3600}
            if external_id:
                kwargs["ExternalId"] = external_id
            c = sts.assume_role(**kwargs)["Credentials"]
            sess = boto3.session.Session(aws_access_key_id=c["AccessKeyId"], aws_secret_access_key=c["SecretAccessKey"],
                                         aws_session_token=c["SessionToken"], region_name=region)
            self._cache[key] = (sess, c["Expiration"])
            return sess


class AwsTarget:
    def __init__(self, settings: Settings, get_customer: Callable[[str], Customer | None],
                 sessions: RoleSessions | None = None, sleep: Callable[[float], None] = time.sleep):
        self.s, self._get_customer, self.sessions, self._sleep = settings, get_customer, sessions or RoleSessions(), sleep

    # ------------------------------------------------------------ plumbing
    def _customer(self, customer_id: str) -> Customer:
        c = self._get_customer(customer_id)
        if c is None:
            raise TargetError(f"unknown customer '{customer_id}'")
        return c

    def _client(self, customer_id: str, service: str, write: bool = False):
        c = self._customer(customer_id)
        role = c.write_role_arn if write else c.read_role_arn
        sess = self.sessions.session(role, c.external_id, c.region, f"{'w' if write else 'r'}-{customer_id}")
        return sess.client(service)

    # ------------------------------------------------------------ reads (read-only role)
    def get_metrics(self, customer_id: str, resource_id: str) -> dict[str, float]:
        cluster, service = parse_resource(resource_id)
        specs = {
            "CPUUtilization": ("AWS/ECS", [("ClusterName", cluster), ("ServiceName", service)], "Average"),
            "MemoryUtilization": ("AWS/ECS", [("ClusterName", cluster), ("ServiceName", service)], "Average"),
            "5xxErrorRate": ("NOC/App", [("ServiceName", service)], "Average"),
            "RequestCount": ("NOC/App", [("ServiceName", service)], "Sum"),
        }
        queries = [{"Id": f"m{i}", "MetricStat": {"Metric": {"Namespace": ns, "MetricName": name,
                    "Dimensions": [{"Name": k, "Value": v} for k, v in dims]}, "Period": 60, "Stat": stat}}
                   for i, (name, (ns, dims, stat)) in enumerate(specs.items())]
        now = datetime.now(timezone.utc)
        res = self._client(customer_id, "cloudwatch").get_metric_data(
            MetricDataQueries=queries, StartTime=now - timedelta(minutes=15), EndTime=now + timedelta(minutes=1),
            ScanBy="TimestampDescending")
        out: dict[str, float] = {}
        for name, r in zip(specs, sorted(res["MetricDataResults"], key=lambda x: x["Id"])):
            if r["Values"]:
                out[name] = round(float(r["Values"][0]), 2)   # newest datapoint; missing metrics are omitted, never invented
        return out

    def get_logs(self, customer_id: str, resource_id: str, limit: int = 20) -> list[str]:
        _, service = parse_resource(resource_id)
        logs = self._client(customer_id, "logs")
        start = int((datetime.now(timezone.utc) - timedelta(minutes=30)).timestamp() * 1000)
        try:
            events = logs.filter_log_events(logGroupName=f"/ecs/{service}", startTime=start, limit=200)["events"]
        except logs.exceptions.ResourceNotFoundException:
            return [f"(no log group /ecs/{service})"]
        lines = [e["message"].rstrip() for e in events]
        return [l for l in lines if not l.startswith('{"_aws"')][-limit:]   # drop Embedded Metric Format noise

    def _service(self, ecs, cluster: str, service: str) -> dict:
        r = ecs.describe_services(cluster=cluster, services=[service])
        if not r["services"]:
            raise TargetError(f"ECS service {cluster}/{service} not found")
        return r["services"][0]

    def _revisions(self, ecs, family: str) -> list[str]:
        arns, token = [], None
        while True:
            kw = {"familyPrefix": family, "status": "ACTIVE", **({"nextToken": token} if token else {})}
            r = ecs.list_task_definitions(**kw)
            arns += [a for a in r["taskDefinitionArns"] if a.rsplit("/", 1)[1].rsplit(":", 1)[0] == family]
            token = r.get("nextToken")
            if not token:
                return sorted(arns, key=_revision)   # do not trust API ordering

    def get_recent_deployments(self, customer_id: str, resource_id: str) -> list[dict]:
        cluster, service = parse_resource(resource_id)
        ecs = self._client(customer_id, "ecs")
        svc = self._service(ecs, cluster, service)
        primary = next((d for d in svc["deployments"] if d["status"] == "PRIMARY"), None)
        if not primary:
            return []
        family = primary["taskDefinition"].rsplit("/", 1)[1].rsplit(":", 1)[0]
        cur = _revision(primary["taskDefinition"])
        older = [a for a in self._revisions(ecs, family) if _revision(a) < cur]
        age = (datetime.now(timezone.utc) - primary["createdAt"]).total_seconds() / 60
        return [{"version": f"{family}:{cur}", "minutes_ago": round(max(age, 0), 1),
                 "previous_version": f"{family}:{_revision(older[-1])}" if older else None,
                 "rollout_state": primary.get("rolloutState")}]

    def alarm_state(self, customer_id: str, resource_id: str) -> str:
        """Used for verification: waits until no alarm for the service is firing, or the timeout expires."""
        _, service = parse_resource(resource_id)
        cw = self._client(customer_id, "cloudwatch")
        deadline = time.monotonic() + self.s.verify_timeout_s
        while True:
            alarms = cw.describe_alarms(AlarmNamePrefix=f"noc-{service}-", AlarmTypes=["MetricAlarm"])["MetricAlarms"]
            firing = [a for a in alarms if a["StateValue"] == "ALARM"]
            if not alarms:
                raise TargetError(f"no alarms named 'noc-{service}-*' exist, cannot verify")
            if not firing:
                return "OK"
            if time.monotonic() >= deadline:
                return "ALARM"
            self._sleep(self.s.verify_poll_s)

    # ------------------------------------------------------------ writes (narrow write role, post-approval only)
    def apply_action(self, customer_id: str, resource_id: str, action: ActionType) -> str:
        cluster, service = parse_resource(resource_id)
        ecs = self._client(customer_id, "ecs", write=True)
        svc = self._service(ecs, cluster, service)

        if action == ActionType.RESTART_SERVICE:
            ecs.update_service(cluster=cluster, service=service, forceNewDeployment=True)
            return f"restart_service: forced a new deployment of {resource_id} (desired {svc['desiredCount']})"

        if action == ActionType.SCALE_OUT:
            cur = svc["desiredCount"]
            new = min(max(cur * 2, cur + 1), self.s.max_tasks)
            if new <= cur:
                return f"scale_out: {resource_id} already at the ceiling ({cur} of max {self.s.max_tasks}); no change"
            ecs.update_service(cluster=cluster, service=service, desiredCount=new)
            return f"scale_out: {resource_id} desired count {cur} -> {new}"

        if action == ActionType.ROLLBACK_DEPLOYMENT:
            primary = next((d for d in svc["deployments"] if d["status"] == "PRIMARY"), None)
            if not primary:
                raise TargetError("no primary deployment to roll back from")
            family = primary["taskDefinition"].rsplit("/", 1)[1].rsplit(":", 1)[0]
            older = [a for a in self._revisions(ecs, family) if _revision(a) < _revision(primary["taskDefinition"])]
            if not older:
                raise TargetError(f"no earlier task definition revision of '{family}' to roll back to")
            ecs.update_service(cluster=cluster, service=service, taskDefinition=older[-1])
            return f"rollback_deployment: {resource_id} {primary['taskDefinition'].rsplit('/',1)[1]} -> {older[-1].rsplit('/',1)[1]}"

        raise TargetError(f"action '{action.value}' is not an executable action")
