import pytest

from conftest import fire
from noc.models import ActionType, Alert, EventKind, Status

EXPECTED = {"memory_leak": ActionType.RESTART_SERVICE, "traffic_spike": ActionType.SCALE_OUT,
            "bad_deploy": ActionType.ROLLBACK_DEPLOYMENT}


@pytest.mark.parametrize("fault", EXPECTED)
def test_fault_goes_to_approval_then_resolves(env, fault):
    inc = fire(env, fault)
    assert inc.status == Status.AWAITING_APPROVAL
    assert inc.proposal.action == EXPECTED[fault]
    assert env.target.actions_log == [], "nothing may execute before approval"

    inc = env.wf.approve(inc.id, "alice")
    assert inc.status == Status.RESOLVED and inc.verified is True
    assert inc.approved_by == "human:alice"
    assert env.target.actions_log == [("acme-retail", "orders-service", EXPECTED[fault].value)]
    kinds = [e.kind for e in env.store.list_events(inc.id)]
    for k in (EventKind.ALERT_RECEIVED, EventKind.TRIAGE, EventKind.INVESTIGATION, EventKind.FIX_PROPOSED,
              EventKind.POLICY_CHECK, EventKind.APPROVAL_REQUESTED, EventKind.APPROVED,
              EventKind.FIX_EXECUTED, EventKind.VERIFIED, EventKind.REPORT):
        assert k in kinds
    assert inc.summary


def test_reject_executes_nothing(env):
    inc = fire(env, "memory_leak")
    inc = env.wf.reject(inc.id, "bob", "not now")
    assert inc.status == Status.REJECTED
    assert env.target.actions_log == []
    assert env.target.alarm_state("acme-retail", "orders-service") == "ALARM"


def test_wrong_fix_fails_verification_and_escalates(env):
    inc = fire(env, "memory_leak")
    inc.proposal.action = ActionType.SCALE_OUT  # a fix that does not address the fault
    env.store.save_incident(inc)
    inc = env.wf.approve(inc.id, "alice")
    assert inc.status == Status.ESCALATED and inc.verified is False


def test_cannot_approve_twice_or_when_not_waiting(env):
    inc = fire(env, "traffic_spike")
    env.wf.approve(inc.id, "alice")
    with pytest.raises(ValueError):
        env.wf.approve(inc.id, "alice")


def test_unknown_signal_escalates_without_any_action(env):
    alert = Alert(customer_id="acme-retail", alarm_name="Weird", resource_id="mystery", metric="DiskQueue", value=9, threshold=5)
    inc = env.wf.run(env.wf.ingest(alert).id)
    assert inc.status == Status.ESCALATED and inc.proposal.action == ActionType.ESCALATE
    assert env.target.actions_log == []


def test_unknown_customer_is_blocked_by_policy(env):
    alert = env.target.inject("ghost", "svc", "memory_leak")
    inc = env.wf.run(env.wf.ingest(alert).id)
    assert inc.status == Status.ESCALATED and env.target.actions_log == []


def test_memory_recognises_repeat_incident(env):
    first = env.wf.approve(fire(env, "memory_leak").id, "alice")
    assert first.memory_hit_id is None
    second = fire(env, "memory_leak")
    assert second.memory_hit_id == first.id
    assert any("past incident" in e or "Similar past" in e for e in second.evidence)
    assert second.confidence > first.confidence


def test_memory_does_not_cross_match_different_faults(env):
    env.wf.approve(fire(env, "memory_leak").id, "alice")
    other = fire(env, "bad_deploy", resource="payments")
    assert other.memory_hit_id is None


def test_auto_approve_only_low_risk_for_opted_in_customer(env):
    env.settings.auto_approve_low_risk = True
    env.settings.auto_approve_customers = {"acme-retail"}
    assert fire(env, "memory_leak").status == Status.RESOLVED                      # low risk, opted in
    assert fire(env, "bad_deploy", resource="pay").status == Status.AWAITING_APPROVAL   # rollback always needs a human
    assert fire(env, "memory_leak", customer="globex-fintech").status == Status.AWAITING_APPROVAL  # not opted in


def test_audit_trail_records_actor_and_tool_calls(env):
    inc = env.wf.approve(fire(env, "bad_deploy").id, "carol")
    d = env.analytics.incident_detail(inc.id)
    actors = {e["actor"] for e in d["audit"]}
    assert {"human:carol", "executor", "policy", "investigator"} <= actors
    assert all(e["data"].get("read_only") for e in d["audit"] if e["kind"] == "tool_call")


def test_approve_async_claims_once_and_survives_target_errors(env):
    import time
    inc = fire(env, "memory_leak")
    env.wf.approve_async(inc.id, "alice")
    with pytest.raises(ValueError):                 # a second click cannot run the fix twice
        env.wf.approve_async(inc.id, "alice")
    for _ in range(100):
        if env.store.get_incident(inc.id).status == Status.RESOLVED:
            break
        time.sleep(0.02)
    assert env.store.get_incident(inc.id).status == Status.RESOLVED
    assert len(env.target.actions_log) == 1

    inc2 = fire(env, "traffic_spike", resource="web")
    env.target.apply_action = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("AccessDenied"))
    env.wf.approve_async(inc2.id, "alice")
    for _ in range(100):
        if env.store.get_incident(inc2.id).status == Status.ESCALATED:
            break
        time.sleep(0.02)
    assert env.store.get_incident(inc2.id).status == Status.ESCALATED     # never stuck in 'executing'


def test_agentcore_memory_adapter_dual_writes_and_reads_and_never_blocks(env):
    from noc.memory_agentcore import AgentCoreMemory

    class Stub:
        def __init__(self): self.events, self.fail = [], False
        def create_event(self, **kw):
            if self.fail: raise RuntimeError("throttled")
            self.events.append(kw)
        def retrieve_memories(self, **kw):
            if self.fail: raise RuntimeError("throttled")
            return [{"content": {"text": "restart_service fixed a memory leak on orders last week"}}]

    env.settings.memory_id = "mem-1"
    stub = Stub()
    env.wf.memory = AgentCoreMemory(env.store, env.settings, client=stub)

    inc = env.wf.approve(fire(env, "memory_leak").id, "alice")
    assert inc.status == Status.RESOLVED
    assert stub.events and stub.events[0]["actor_id"] == "customer-acme-retail" and stub.events[0]["session_id"] == inc.id
    assert [m[1] for m in stub.events[0]["messages"]] == ["USER", "ASSISTANT"]

    second = fire(env, "memory_leak", resource="svc2")
    assert any(e.startswith("AgentCore Memory:") for e in second.evidence)
    assert any(e.actor == "agentcore-memory" for e in env.store.list_events(second.id))

    stub.fail = True                      # AgentCore down: incident handling must be unaffected
    third = fire(env, "traffic_spike", resource="svc3")
    assert third.status == Status.AWAITING_APPROVAL
    assert env.wf.approve(third.id, "alice").status == Status.RESOLVED
