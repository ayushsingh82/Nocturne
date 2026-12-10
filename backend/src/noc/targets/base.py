from __future__ import annotations

from typing import Protocol

from ..models import ActionType


class Target(Protocol):
    """What the agents can see and do in a customer environment.

    Reads use the customer's read-only role; apply_action uses the narrow write role.
    SimulatedTarget implements this offline; an AwsTarget (CloudWatch, ECS, SSM via
    cross-account roles) implements the same interface in production.
    """

    def get_metrics(self, customer_id: str, resource_id: str) -> dict[str, float]: ...
    def get_logs(self, customer_id: str, resource_id: str, limit: int = 20) -> list[str]: ...
    def get_recent_deployments(self, customer_id: str, resource_id: str) -> list[dict]: ...
    def alarm_state(self, customer_id: str, resource_id: str) -> str: ...
    def apply_action(self, customer_id: str, resource_id: str, action: ActionType) -> str: ...
