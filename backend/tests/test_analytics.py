from datetime import timedelta

from conftest import fire
from noc.models import Baseline, Status


def test_summary_counts_and_rates(env):
    env.wf.approve(fire(env, "memory_leak").id, "a")
    env.wf.approve(fire(env, "traffic_spike", resource="web").id, "a")
    env.wf.reject(fire(env, "bad_deploy", resource="pay").id, "a")
    s = env.analytics.summary()
    assert s["counts"]["total"] == 3 and s["counts"]["resolved"] == 2 and s["counts"]["rejected"] == 1
    assert abs(s["rates"]["automation_rate"] - 2 / 3) < 1e-9
    assert s["rates"]["sla_compliance"] == 1.0
    assert s["mttr_seconds"]["mean"] is not None and s["mttr_seconds"]["mean"] < 60
    assert s["by_action"]["restart_service"] == 1
    assert "investigator" in s["agent_performance"]["avg_step_ms"]


def test_time_saved_uses_configured_baseline_then_measured(env):
    env.wf.approve(fire(env, "memory_leak").id, "a")
    s = env.analytics.summary("acme-retail")
    assert s["baseline"]["mttr_minutes"] == 45
    assert 0.74 < s["impact"]["time_saved_hours"] < 0.76          # ~45 min saved
    env.store.add_baseline(Baseline(customer_id="acme-retail", fault="memory_leak", minutes=30))
    env.store.add_baseline(Baseline(customer_id="acme-retail", fault="memory_leak", minutes=50))
    s = env.analytics.summary("acme-retail")
    assert s["baseline"]["mttr_minutes"] == 40 and "measured" in s["baseline"]["sources"]["acme-retail"]
    assert 0.65 < s["impact"]["time_saved_hours"] < 0.67          # ~40 min saved


def test_mttr_includes_approval_wait_but_agent_time_excludes_it(env):
    inc = fire(env, "memory_leak")
    shift = timedelta(seconds=120)                                # simulate a 2 minute wait for the human
    inc.detected_at, inc.created_at, inc.proposed_at = inc.detected_at - shift, inc.created_at - shift, inc.proposed_at - shift
    env.store.save_incident(inc)
    inc = env.wf.approve(inc.id, "a")
    d = env.analytics.incident_detail(inc.id)["durations"]
    assert d["approval_wait_seconds"] >= 120
    assert d["mttr_seconds"] >= d["approval_wait_seconds"]
    assert d["agent_time_seconds"] < 5


def test_customer_report_and_timeseries(env):
    env.wf.approve(fire(env, "memory_leak").id, "a")
    r = env.analytics.customer_report("acme-retail")
    assert r["headline"]["incidents_handled"] == 1 and r["incidents"][0]["summary"]
    assert env.analytics.customer_report("nope") is None
    ts = env.analytics.timeseries(hours=1)
    assert ts and ts[0]["incidents"] == 1 and ts[0]["resolved"] == 1


def test_filters_by_customer(env):
    env.wf.approve(fire(env, "memory_leak").id, "a")
    fire(env, "traffic_spike", customer="globex-fintech", resource="web")
    assert env.analytics.summary("acme-retail")["counts"]["total"] == 1
    assert env.analytics.summary("globex-fintech")["counts"]["awaiting_approval"] == 1
    assert env.analytics.summary()["counts"]["total"] == 2
