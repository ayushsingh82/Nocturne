from datetime import timedelta

from moto import mock_aws

from conftest import new_dynamo_store
from noc.models import Alert, Baseline, Event, EventKind, Incident, Status, utcnow


def inc(i, customer="a", status=Status.RESOLVED, age_min=0):
    t = utcnow() - timedelta(minutes=age_min)
    al = Alert(customer_id=customer, alarm_name="x", resource_id="c/s", metric="m", value=1, threshold=1, fired_at=t)
    return Incident(id=f"INC-{i}", customer_id=customer, alert=al, status=status, detected_at=t, created_at=t)


def test_incidents_newest_first_with_filters_since_and_limit(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x"); monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        s = new_dynamo_store()
        s.save_incident(inc(1, "a", age_min=30)); s.save_incident(inc(2, "b", Status.ESCALATED, age_min=20)); s.save_incident(inc(3, "a", age_min=10))
        assert [i.id for i in s.list_incidents()] == ["INC-3", "INC-2", "INC-1"]
        assert [i.id for i in s.list_incidents(customer_id="a")] == ["INC-3", "INC-1"]
        assert [i.id for i in s.list_incidents(status=Status.ESCALATED)] == ["INC-2"]
        assert [i.id for i in s.list_incidents(since=utcnow() - timedelta(minutes=25))] == ["INC-3", "INC-2"]
        assert [i.id for i in s.list_incidents(limit=1)] == ["INC-3"]
        changed = s.get_incident("INC-1"); changed.status = Status.REJECTED   # update like the workflow: load, change, re-save
        s.save_incident(changed)                                              # keeps ONE row, with the new status
        assert len(s.list_incidents()) == 3 and s.get_incident("INC-1").status == Status.REJECTED
        assert s.get_incident("INC-NOPE") is None


def test_event_ids_increase_and_after_id_and_per_incident_reads(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x"); monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        s = new_dynamo_store()
        ids = [s.add_event(Event(incident_id="A" if n % 2 else "B", kind=EventKind.TRIAGE, actor="t", summary=str(n))).id for n in range(6)]
        assert ids == sorted(ids) and len(set(ids)) == 6
        assert [e.summary for e in s.list_events()] == ["0", "1", "2", "3", "4", "5"]
        assert [e.summary for e in s.list_events(after_id=ids[3])] == ["4", "5"]
        assert [e.summary for e in s.list_events(incident_id="A")] == ["1", "3", "5"]
        assert [e.id for e in s.list_events(incident_id="A")] == [ids[1], ids[3], ids[5]]
        assert len(s.list_events(limit=2)) == 2


def test_baselines_and_memory_roundtrip(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x"); monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        s = new_dynamo_store()
        b1 = s.add_baseline(Baseline(customer_id="a", fault="f", minutes=30)); b2 = s.add_baseline(Baseline(customer_id="b", fault="f", minutes=50))
        assert b2.id == b1.id + 1
        assert [b.minutes for b in s.list_baselines("a")] == [30] and len(s.list_baselines()) == 2
        s.save_memory("INC-1", "a", {"metric": "m", "resolved": True})
        assert s.list_memory() == [{"incident_id": "INC-1", "metric": "m", "resolved": True, "customer_id": "a"}]
