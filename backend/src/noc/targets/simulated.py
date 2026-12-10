"""Simulated customer environments with injectable faults (offline demo + tests)."""
from __future__ import annotations

import threading

from ..models import ActionType, Alert, utcnow

FAULTS: dict[str, dict] = {
    "memory_leak": {
        "alarm": "HighMemoryUtilization", "metric": "MemoryUtilization", "value": 96.0, "threshold": 85.0,
        "fix": ActionType.RESTART_SERVICE,
        "metrics": {"MemoryUtilization": 96.0, "CPUUtilization": 41.0, "5xxErrorRate": 1.2, "RequestCount": 1200},
        "logs": [
            "WARN  heap usage 92% after GC (old gen not shrinking)",
            "WARN  heap usage 94% after GC (old gen not shrinking)",
            "ERROR java.lang.OutOfMemoryError: Java heap space in OrderCache.put",
            "INFO  container restarted by orchestrator 3 times in 20 min",
            "ERROR GC overhead limit exceeded",
        ],
        "deploy_minutes_ago": 3 * 24 * 60,
    },
    "traffic_spike": {
        "alarm": "HighCPUUtilization", "metric": "CPUUtilization", "value": 95.0, "threshold": 80.0,
        "fix": ActionType.SCALE_OUT,
        "metrics": {"MemoryUtilization": 55.0, "CPUUtilization": 95.0, "5xxErrorRate": 3.5, "RequestCount": 9800},
        "logs": [
            "INFO  request rate 8x baseline from /checkout",
            "WARN  worker pool saturated, queueing requests",
            "WARN  p99 latency 4200ms (SLO 800ms)",
            "INFO  autoscaling at max capacity 2/2 tasks",
            "ERROR upstream timeout after 3000ms",
        ],
        "deploy_minutes_ago": 2 * 24 * 60,
    },
    "bad_deploy": {
        "alarm": "High5xxErrorRate", "metric": "5xxErrorRate", "value": 18.0, "threshold": 5.0,
        "fix": ActionType.ROLLBACK_DEPLOYMENT,
        "metrics": {"MemoryUtilization": 48.0, "CPUUtilization": 52.0, "5xxErrorRate": 18.0, "RequestCount": 1500},
        "logs": [
            "INFO  deployment v2.4.1 started",
            "ERROR NullPointerException in PaymentHandler.process (new in v2.4.1)",
            "ERROR 500 POST /api/payments (rate climbing since deploy)",
            "ERROR NullPointerException in PaymentHandler.process",
            "WARN  health check failing intermittently",
        ],
        "deploy_minutes_ago": 6,
    },
}
HEALTHY = {"MemoryUtilization": 45.0, "CPUUtilization": 35.0, "5xxErrorRate": 0.3, "RequestCount": 1100}


class SimulatedTarget:
    def __init__(self) -> None:
        self._faults: dict[tuple[str, str], str] = {}
        self._lock = threading.Lock()
        self.actions_log: list[tuple[str, str, str]] = []

    def inject(self, customer_id: str, resource_id: str, fault: str) -> Alert:
        if fault not in FAULTS:
            raise ValueError(f"unknown fault '{fault}', choose from {sorted(FAULTS)}")
        with self._lock:
            self._faults[(customer_id, resource_id)] = fault
        f = FAULTS[fault]
        return Alert(customer_id=customer_id, alarm_name=f["alarm"], resource_id=resource_id,
                     metric=f["metric"], value=f["value"], threshold=f["threshold"], fired_at=utcnow())

    def _fault(self, customer_id: str, resource_id: str) -> dict | None:
        name = self._faults.get((customer_id, resource_id))
        return FAULTS[name] if name else None

    def get_metrics(self, customer_id: str, resource_id: str) -> dict[str, float]:
        f = self._fault(customer_id, resource_id)
        return dict(f["metrics"]) if f else dict(HEALTHY)

    def get_logs(self, customer_id: str, resource_id: str, limit: int = 20) -> list[str]:
        f = self._fault(customer_id, resource_id)
        return (f["logs"] if f else ["INFO  all health checks passing"])[:limit]

    def get_recent_deployments(self, customer_id: str, resource_id: str) -> list[dict]:
        f = self._fault(customer_id, resource_id)
        mins = f["deploy_minutes_ago"] if f else 5 * 24 * 60
        return [{"version": "v2.4.1" if f and mins < 60 else "v2.4.0", "minutes_ago": mins,
                 "previous_version": "v2.4.0" if f and mins < 60 else "v2.3.9"}]

    def alarm_state(self, customer_id: str, resource_id: str) -> str:
        return "ALARM" if self._fault(customer_id, resource_id) else "OK"

    def apply_action(self, customer_id: str, resource_id: str, action: ActionType) -> str:
        self.actions_log.append((customer_id, resource_id, action.value))
        f = self._fault(customer_id, resource_id)
        if f and f["fix"] == action:
            with self._lock:
                self._faults.pop((customer_id, resource_id), None)
            return f"{action.value} applied on {resource_id}; service healthy"
        return f"{action.value} applied on {resource_id}; no improvement observed"
