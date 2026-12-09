"""Tracking: every step of every incident becomes a timed, append-only event.

The timeline view, the audit trail and all dashboard metrics are derived from these events
plus the incident timestamps. Nothing is tracked anywhere else.
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Iterator

from .models import Event, EventKind
from .store import Store


class Recorder:
    def __init__(self, store: Store):
        self.store = store

    def event(self, incident_id: str, kind: EventKind, actor: str, summary: str,
              data: dict[str, Any] | None = None, duration_ms: int | None = None) -> Event:
        return self.store.add_event(Event(incident_id=incident_id, kind=kind, actor=actor,
                                          summary=summary, data=data or {}, duration_ms=duration_ms))

    @contextmanager
    def timed(self) -> Iterator[dict]:
        """Yields a dict; after the block it holds {'ms': elapsed}."""
        out: dict = {}
        t0 = time.perf_counter()
        try:
            yield out
        finally:
            out["ms"] = int((time.perf_counter() - t0) * 1000)
