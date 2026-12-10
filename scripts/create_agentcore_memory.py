#!/usr/bin/env python3
"""Create the AgentCore Memory resource the NOC backend uses. Prints the id to set as NOC_MEMORY_ID.

The namespace template resolves per actor; the backend writes events with actor_id 'customer-<id>' and
reads from '/customers/customer-<id>/' (NOC_MEMORY_NAMESPACE). Needs AWS credentials with AgentCore access.
Untested against real AWS.
"""
import os
import sys

from bedrock_agentcore.memory import MemoryClient

client = MemoryClient(region_name=os.getenv("AWS_REGION", "us-east-1"))
mem = client.create_memory_and_wait(
    name="noc_incident_memory",
    description="Past incidents and what fixed them, per customer",
    strategies=[{"semanticMemoryStrategy": {"name": "incidents", "namespaces": ["/customers/{actorId}/"]}}],
)
print(mem["id"])
print("export NOC_MEMORY=agentcore NOC_MEMORY_ID=" + mem["id"], file=sys.stderr)
