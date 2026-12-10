# Nocturne: Devpost submission text (draft)

> Replace every TODO with a real, measured value. Delete any claim about a service that is not
> actually deployed. Do not submit placeholders.

## Track

Track 1: Run Your MSP Better

## AWS AI services used (keep only what is true at submission)

| Service | How it is used | Deployed? |
|---|---|---|
| Amazon Bedrock | Reasoning for the Triage, Investigator, Remediator and Reporter agents | TODO |
| Strands Agents | Agent framework with typed outputs and read-only tools | TODO |
| Amazon Bedrock AgentCore Memory | Per-customer long-term memory of past incidents and fixes | TODO |
| Amazon Bedrock AgentCore Runtime | Hosting the agent workflow (`backend/agentcore_app.py`) | TODO, optional |
| AWS Frontier Agents (DevOps Agent) | Triggered in parallel through its webhook for each incident; its analysis stays in its Agent Space and is not consumed by our workflow. Claim only if actually deployed and shown | TODO, optional |

## Title

AI NOC Agent: autonomous incident response across customer accounts

## Short description

An AI NOC for MSPs. Alarms from many customer AWS accounts flow into one control plane where Strands agents on Amazon Bedrock triage the incident, investigate with read-only tools, recall similar past incidents, and propose one safe fix. A human approves, the fix runs with a narrow cross-account role, the system verifies recovery and escalates if it did not work, and every step is audited.

## Problem

MSP on-call engineers spend most of an incident on investigation: working out which customer and resource, reading logs and metrics, and remembering what fixed it last time. Across dozens of accounts this is slow, inconsistent, and does not scale with headcount.

## What it does

| Feature | Detail |
|---|---|
| Multi-customer | One control plane, per-customer read and write roles with ExternalId |
| Investigation | Agents read metrics, logs and recent deployments and cite evidence |
| Memory | Recognises repeat incidents and what fixed them (local store plus AgentCore Memory) |
| Safe remediation | Three allowed actions (restart, scale out, rollback), human approval, verification, automatic escalation if the fix did not work |
| Audit | Every decision, tool call, approval and execution is recorded with actor and time |
| Outcomes | KPIs for the MSP and a customer-facing report: MTTR, agent time, time saved, SLA compliance, automation rate |

## Measurable outcome (fill from real runs)

Generate this table instead of typing it: `python scripts/submission_table.py --api <ApiUrl> --key <key>`.
It refuses to print unless the data is live, at least 3 incidents resolved, and the baseline was timed by hand.

| Metric | Manual baseline | With the agent |
|---|---|---|
| Mean time to resolve | TODO min (measured, n=TODO) | TODO s (measured, n=TODO) |
| Time the agent needed (excluding human approval wait) | n/a | TODO s |
| Fixes verified as resolved | n/a | TODO of TODO |

State how baselines were measured and that MTTR includes the human approval wait.

## How AWS services are essential

TODO: one short paragraph, true to what is deployed. Example shape: the agents cannot reason over logs and
metrics without Bedrock; AgentCore Memory is what lets a repeat incident be recognised across sessions; the
cross-account IAM design is what makes it safe for an MSP to act in customer accounts.

## Production readiness

Least-privilege cross-account roles, ExternalId, allow-listed actions, human approval, one-time atomic
approval, post-fix verification with escalation, fallback when the model is unavailable, full audit trail,
infrastructure as code (CDK), automated tests. Honest limits: ECS only, one API task (in-process approval lock), HTTP unless an ACM certificate is supplied.

## Links

| Item | Value |
|---|---|
| Deployed URL | TODO |
| Repo | TODO (private; shared with testing@devpost.com and aws-msp@amazon.com) |
| Demo video | TODO (public YouTube) |
| Architecture diagram | `docs/architecture.svg` (source: `docs/architecture.mmd`) |
| HLD | `docs/HLD.md` |
