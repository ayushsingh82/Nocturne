import importlib.util
import json
import pathlib

spec = importlib.util.spec_from_file_location("forwarder", pathlib.Path(__file__).resolve().parents[1] / "lambda" / "forwarder.py")
fw = importlib.util.module_from_spec(spec); spec.loader.exec_module(fw)


def ev(state, name="noc-acme-orders-memory", reason=None):
    return {"time": "2026-12-10T10:00:00Z", "detail": {"alarmName": name, "state": {"value": state, "reasonData": reason}}}


def test_alarm_becomes_alert_with_value_and_threshold_from_reason_data():
    a = fw.build_alert(ev("ALARM", reason=json.dumps({"recentDatapoints": [90.5, 96.1], "threshold": 85.0})), "acme", "acme/acme-orders", "us-east-1")
    assert a["metric"] == "MemoryUtilization" and a["value"] == 96.1 and a["threshold"] == 85.0
    assert a["resource_id"] == "acme/acme-orders" and a["customer_id"] == "acme" and a["fired_at"] == "2026-12-10T10:00:00Z"


def test_ok_state_is_ignored_and_bad_reason_data_does_not_crash():
    assert fw.build_alert(ev("OK"), "acme", "r", "x") is None
    a = fw.build_alert(ev("ALARM", "noc-acme-orders-5xx", reason="not json"), "acme", "r", "x")
    assert a["metric"] == "5xxErrorRate" and a["threshold"] == 5.0 and a["value"] == 0.0


def test_api_key_prefers_env_then_fetches_and_caches_the_secret():
    fw._KEY_CACHE.clear()
    assert fw.api_key({"MSP_API_KEY": "plain"}) == "plain"
    assert fw.api_key({}) == ""
    calls = []

    class Stub:
        def get_secret_value(self, SecretId):
            calls.append(SecretId); return {"SecretString": "from-secret"}
    env = {"MSP_API_KEY_SECRET_ARN": "arn:aws:secretsmanager:us-east-1:1:secret:k"}
    assert fw.api_key(env, Stub()) == "from-secret" and fw.api_key(env, Stub()) == "from-secret"
    assert len(calls) == 1, "the secret must be fetched once per warm container, not per alarm"
