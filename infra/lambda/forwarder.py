"""CloudWatch alarm state change -> POST /api/alerts on the MSP NOC backend. Stdlib only."""
import json
import os
import urllib.request

# alarm suffix -> (metric name, default threshold), used when reasonData does not carry them
KNOWN = {"memory": ("MemoryUtilization", 85.0), "cpu": ("CPUUtilization", 80.0), "5xx": ("5xxErrorRate", 5.0)}


def build_alert(event: dict, customer_id: str, resource_id: str, region: str) -> dict | None:
    d = event.get("detail", {})
    if d.get("state", {}).get("value") != "ALARM":
        return None
    name = d.get("alarmName", "")
    metric, threshold = KNOWN.get(name.rsplit("-", 1)[-1], (name, 0.0))
    value = 0.0
    try:
        rd = json.loads(d.get("state", {}).get("reasonData") or "{}")
        pts = rd.get("recentDatapoints") or []
        value = float(pts[-1]) if pts else 0.0
        threshold = float(rd.get("threshold", threshold))
    except (ValueError, TypeError):
        pass
    return {"customer_id": customer_id, "alarm_name": name, "resource_id": resource_id,
            "resource_type": "ecs_service", "metric": metric, "value": value, "threshold": threshold,
            "region": region, "fired_at": event.get("time")}


_KEY_CACHE = {}


def api_key(env=None, secrets_client=None):
    """Plaintext env var if present, else fetch (and cache) the Secrets Manager secret named by MSP_API_KEY_SECRET_ARN."""
    env = os.environ if env is None else env
    if env.get("MSP_API_KEY"):
        return env["MSP_API_KEY"]
    arn = env.get("MSP_API_KEY_SECRET_ARN")
    if not arn:
        return ""
    if arn not in _KEY_CACHE:
        if secrets_client is None:
            import boto3
            secrets_client = boto3.client("secretsmanager")
        _KEY_CACHE[arn] = secrets_client.get_secret_value(SecretId=arn)["SecretString"]
    return _KEY_CACHE[arn]


def handler(event, context):
    alert = build_alert(event, os.environ["CUSTOMER_ID"], os.environ["RESOURCE_ID"], os.environ.get("AWS_REGION", ""))
    if alert is None:
        return {"skipped": True}
    req = urllib.request.Request(os.environ["MSP_API_URL"].rstrip("/") + "/api/alerts",
                                 data=json.dumps(alert).encode(), method="POST",
                                 headers={"content-type": "application/json", "x-api-key": api_key()})
    with urllib.request.urlopen(req, timeout=10) as r:
        return {"status": r.status, "body": r.read().decode()[:200]}
