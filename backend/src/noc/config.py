from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Settings:
    db_path: str = field(default_factory=lambda: os.getenv("NOC_DB_PATH", "noc.db"))
    # offline = deterministic rule-based agents (no AWS needed); bedrock = Strands agents on Amazon Bedrock
    agent_mode: str = field(default_factory=lambda: os.getenv("NOC_AGENT_MODE", "offline"))
    model_id: str = field(default_factory=lambda: os.getenv("NOC_MODEL_ID", "us.anthropic.claude-sonnet-4-5-20250929-v1:0"))
    region: str = field(default_factory=lambda: os.getenv("AWS_REGION", "us-east-1"))
    # Production default: a human must approve every write action.
    auto_approve_low_risk: bool = field(default_factory=lambda: os.getenv("NOC_AUTO_APPROVE", "0") == "1")
    min_confidence_to_propose: float = 0.5
    # Strict allow-list of tenant ids that may be auto-approved (empty = none).
    auto_approve_customers: set[str] = field(default_factory=set)
    # sim = SimulatedTarget; aws = AwsTarget (CloudWatch + ECS via cross-account roles)
    target: str = field(default_factory=lambda: os.getenv("NOC_TARGET", "sim"))
    verify_timeout_s: float = field(default_factory=lambda: float(os.getenv("NOC_VERIFY_TIMEOUT_S", "300")))
    verify_poll_s: float = field(default_factory=lambda: float(os.getenv("NOC_VERIFY_POLL_S", "15")))
    max_tasks: int = field(default_factory=lambda: int(os.getenv("NOC_MAX_TASKS", "10")))  # scale-out ceiling
    # local = SQLite similarity memory; agentcore = also write/read Amazon Bedrock AgentCore Memory
    memory: str = field(default_factory=lambda: os.getenv("NOC_MEMORY", "local"))
    memory_id: str = field(default_factory=lambda: os.getenv("NOC_MEMORY_ID", ""))
    memory_namespace: str = field(default_factory=lambda: os.getenv("NOC_MEMORY_NAMESPACE", "/customers/customer-{customer_id}/"))
