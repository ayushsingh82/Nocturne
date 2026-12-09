"""SQLite store. Swap for DynamoDB in production by implementing the same methods."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime

from .models import Baseline, Customer, Event, Incident, Status


class Store:
    def __init__(self, path: str = ":memory:"):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._init()

    def _init(self) -> None:
        with self._lock:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS customers (id TEXT PRIMARY KEY, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS incidents (
                    id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, status TEXT NOT NULL,
                    detected_at TEXT NOT NULL, data TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS ix_inc_cust ON incidents(customer_id, detected_at);
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, incident_id TEXT NOT NULL,
                    ts TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS ix_ev_inc ON events(incident_id, id);
                CREATE TABLE IF NOT EXISTS memory (
                    incident_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS baselines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id TEXT NOT NULL, data TEXT NOT NULL);
                """
            )
            self._db.commit()

    # --- customers
    def upsert_customer(self, c: Customer) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO customers VALUES (?,?)", (c.id, c.model_dump_json()))
            self._db.commit()

    def get_customer(self, customer_id: str) -> Customer | None:
        with self._lock:
            r = self._db.execute("SELECT data FROM customers WHERE id=?", (customer_id,)).fetchone()
        return Customer.model_validate_json(r["data"]) if r else None

    def list_customers(self) -> list[Customer]:
        with self._lock:
            rows = self._db.execute("SELECT data FROM customers ORDER BY id").fetchall()
        return [Customer.model_validate_json(r["data"]) for r in rows]

    # --- incidents
    def save_incident(self, inc: Incident) -> None:
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO incidents VALUES (?,?,?,?,?)",
                (inc.id, inc.customer_id, inc.status.value, inc.detected_at.isoformat(), inc.model_dump_json()),
            )
            self._db.commit()

    def get_incident(self, incident_id: str) -> Incident | None:
        with self._lock:
            r = self._db.execute("SELECT data FROM incidents WHERE id=?", (incident_id,)).fetchone()
        return Incident.model_validate_json(r["data"]) if r else None

    def list_incidents(
        self, customer_id: str | None = None, status: Status | None = None,
        since: datetime | None = None, limit: int = 500,
    ) -> list[Incident]:
        q, args = "SELECT data FROM incidents WHERE 1=1", []
        if customer_id:
            q += " AND customer_id=?"; args.append(customer_id)
        if status:
            q += " AND status=?"; args.append(status.value)
        if since:
            q += " AND detected_at>=?"; args.append(since.isoformat())
        q += " ORDER BY detected_at DESC LIMIT ?"; args.append(limit)
        with self._lock:
            rows = self._db.execute(q, args).fetchall()
        return [Incident.model_validate_json(r["data"]) for r in rows]

    # --- events (timeline + audit)
    def add_event(self, ev: Event) -> Event:
        with self._lock:
            cur = self._db.execute(
                "INSERT INTO events (incident_id, ts, kind, data) VALUES (?,?,?,?)",
                (ev.incident_id, ev.ts.isoformat(), ev.kind.value, ev.model_dump_json()),
            )
            self._db.commit()
            ev.id = cur.lastrowid
        return ev

    def list_events(self, incident_id: str | None = None, after_id: int = 0, limit: int = 500) -> list[Event]:
        q, args = "SELECT id, data FROM events WHERE id>?", [after_id]
        if incident_id:
            q += " AND incident_id=?"; args.append(incident_id)
        q += " ORDER BY id ASC LIMIT ?"; args.append(limit)
        with self._lock:
            rows = self._db.execute(q, args).fetchall()
        out = []
        for r in rows:
            ev = Event.model_validate_json(r["data"]); ev.id = r["id"]; out.append(ev)
        return out

    # --- memory
    def save_memory(self, incident_id: str, customer_id: str, data: dict) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO memory VALUES (?,?,?)", (incident_id, customer_id, json.dumps(data)))
            self._db.commit()

    def list_memory(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT incident_id, customer_id, data FROM memory").fetchall()
        return [{"incident_id": r["incident_id"], "customer_id": r["customer_id"], **json.loads(r["data"])} for r in rows]

    # --- baselines (manual measurements)
    def add_baseline(self, b: Baseline) -> Baseline:
        with self._lock:
            cur = self._db.execute("INSERT INTO baselines (customer_id, data) VALUES (?,?)", (b.customer_id, b.model_dump_json()))
            self._db.commit()
            b.id = cur.lastrowid
        return b

    def list_baselines(self, customer_id: str | None = None) -> list[Baseline]:
        q, args = "SELECT id, data FROM baselines", []
        if customer_id:
            q += " WHERE customer_id=?"; args.append(customer_id)
        with self._lock:
            rows = self._db.execute(q, args).fetchall()
        out = []
        for r in rows:
            b = Baseline.model_validate_json(r["data"]); b.id = r["id"]; out.append(b)
        return out
