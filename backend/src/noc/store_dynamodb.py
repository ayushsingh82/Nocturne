"""DynamoDB store: drop-in for store.Store (same method surface). Production swap for SQLite.

Single table, partition key `pk` (S) + sort key `sk` (S), on-demand billing:

  CUSTOMER      / <customer id>                  customer config
  INC#<id>      / META                           incident by id
  INCIDENTS     / <detected_at iso>#<id>         time-ordered incident index (same payload as META)
  EVT#<inc id>  / <12-digit event id>            events of one incident
  EVENTS        / <12-digit event id>            global event feed (also drives analytics)
  MEMORY        / <incident id>                  incident memory
  BASELINE      / <12-digit id>                  manual baselines
  COUNTER       / EVENT | BASELINE               atomic id counters

Payloads are stored as JSON strings (no float/Decimal surprises). Filters by customer, status and age are
applied in Python after a time-ordered query, which is fine at MSP-demo scale. Events are written twice
(per-incident and global) so both reads are plain key queries.

Limits: workflow approval claims use an in-process lock, so run ONE API task (or add a conditional write).
analytics scans the whole EVENTS partition per summary; add a cache or aggregate item before real scale.
Tested against the moto emulator only.
"""
from __future__ import annotations

import json
from datetime import datetime

import boto3
from boto3.dynamodb.conditions import Key

from .models import Baseline, Customer, Event, Incident, Status


def _n(i: int) -> str:
    return f"{i:012d}"


class DynamoStore:
    def __init__(self, table_name: str, region: str | None = None, table=None):
        self.t = table or boto3.resource("dynamodb", region_name=region).Table(table_name)

    # ------------------------------------------------------------ helpers
    def _put(self, pk: str, sk: str, data: str, **extra) -> None:
        self.t.put_item(Item={"pk": pk, "sk": sk, "data": data, **extra})

    def _query(self, pk: str, *, sk_cond=None, forward=True, limit: int | None = None) -> list[dict]:
        cond = Key("pk").eq(pk) & sk_cond if sk_cond is not None else Key("pk").eq(pk)
        items, kw = [], {"KeyConditionExpression": cond, "ScanIndexForward": forward}
        while True:
            r = self.t.query(**kw)
            items += r["Items"]
            if limit is not None and len(items) >= limit:
                return items[:limit]
            if "LastEvaluatedKey" not in r:
                return items
            kw["ExclusiveStartKey"] = r["LastEvaluatedKey"]

    def _next_id(self, name: str) -> int:
        r = self.t.update_item(Key={"pk": "COUNTER", "sk": name}, UpdateExpression="ADD n :one",
                               ExpressionAttributeValues={":one": 1}, ReturnValues="UPDATED_NEW")
        return int(r["Attributes"]["n"])

    # ------------------------------------------------------------ customers
    def upsert_customer(self, c: Customer) -> None:
        self._put("CUSTOMER", c.id, c.model_dump_json())

    def get_customer(self, customer_id: str) -> Customer | None:
        r = self.t.get_item(Key={"pk": "CUSTOMER", "sk": customer_id}).get("Item")
        return Customer.model_validate_json(r["data"]) if r else None

    def list_customers(self) -> list[Customer]:
        return [Customer.model_validate_json(i["data"]) for i in self._query("CUSTOMER")]

    # ------------------------------------------------------------ incidents
    def save_incident(self, inc: Incident) -> None:
        data = inc.model_dump_json()
        self._put(f"INC#{inc.id}", "META", data)
        self._put("INCIDENTS", f"{inc.detected_at.isoformat()}#{inc.id}", data)

    def get_incident(self, incident_id: str) -> Incident | None:
        r = self.t.get_item(Key={"pk": f"INC#{incident_id}", "sk": "META"}).get("Item")
        return Incident.model_validate_json(r["data"]) if r else None

    def list_incidents(self, customer_id: str | None = None, status: Status | None = None,
                       since: datetime | None = None, limit: int = 500) -> list[Incident]:
        cond = Key("sk").gte(since.isoformat()) if since else None
        out: list[Incident] = []
        for i in self._query("INCIDENTS", sk_cond=cond, forward=False):
            inc = Incident.model_validate_json(i["data"])
            if (customer_id and inc.customer_id != customer_id) or (status and inc.status != status):
                continue
            out.append(inc)
            if len(out) >= limit:
                break
        return out

    # ------------------------------------------------------------ events
    def add_event(self, ev: Event) -> Event:
        ev.id = self._next_id("EVENT")
        data = ev.model_dump_json()
        self._put(f"EVT#{ev.incident_id}", _n(ev.id), data)
        self._put("EVENTS", _n(ev.id), data)
        return ev

    def list_events(self, incident_id: str | None = None, after_id: int = 0, limit: int = 500) -> list[Event]:
        pk = f"EVT#{incident_id}" if incident_id else "EVENTS"
        items = self._query(pk, sk_cond=Key("sk").gt(_n(after_id)), limit=limit)
        return [Event.model_validate_json(i["data"]) for i in items]

    # ------------------------------------------------------------ memory
    def save_memory(self, incident_id: str, customer_id: str, data: dict) -> None:
        self._put("MEMORY", incident_id, json.dumps({**data, "customer_id": customer_id}))

    def list_memory(self) -> list[dict]:
        out = []
        for i in self._query("MEMORY"):
            d = json.loads(i["data"])
            out.append({"incident_id": i["sk"], **d})
        return out

    # ------------------------------------------------------------ baselines
    def add_baseline(self, b: Baseline) -> Baseline:
        b.id = self._next_id("BASELINE")
        self._put("BASELINE", _n(b.id), b.model_dump_json())
        return b

    def list_baselines(self, customer_id: str | None = None) -> list[Baseline]:
        out = []
        for i in self._query("BASELINE"):
            b = Baseline.model_validate_json(i["data"])
            b.id = int(i["sk"])
            if customer_id is None or b.customer_id == customer_id:
                out.append(b)
        return out
