# Nocturne: High Level Design (AI NOC Agent)

Track 1, Run Your MSP Better. An autonomous incident responder for MSP operations.
Diagram: `architecture.mmd` (paste into https://mermaid.live to export an image).

> **Status note.** Sections describe the design. Items marked *(not yet verified on AWS)* are
> implemented and tested only offline or on the moto emulator. Fill the Results section from real runs
> before submitting, and delete anything that is not deployed.

## 1. Problem and users

MSP engineers lose most of an incident to investigation: finding which customer and resource, reading
logs and metrics, recalling a similar past fix. Across many customer accounts this is repetitive and slow.
Users: MSP on-call engineers (approve fixes), MSP managers (see KPIs), customers (see an outcomes report).

## 2. Solution

Alarms from each customer account reach one control plane. A pipeline of agents triages, investigates,
recalls similar past incidents, and proposes exactly one fix from an allow-list. A human approves. The fix
runs with a narrow write role, the system verifies the alarm cleared (and escalates if not), writes a
plain-language report, and remembers the outcome.

## 3. Architecture

| Component | Responsibility | Service |
|---|---|---|
| Customer workload and alarms | The thing being watched; alarms named `noc-<service>-*` | ECS Fargate, CloudWatch |
| Alert forwarder | Alarm state change to `POST /api/alerts` | EventBridge, Lambda |
| NOC API | Ingest, incidents, approvals, dashboard metrics | FastAPI on ECS Fargate + ALB |
| Workflow | State machine: triage, recall, investigate, propose, policy, approve, execute, verify, report, learn | Python |
| Agents | Triage, Investigator, Remediator, Reporter with typed outputs | Strands Agents on Amazon Bedrock |
| Tools | Read-only: metrics, logs, recent deployments | CloudWatch, CloudWatch Logs, ECS |
| Policy engine | Allow-list, blast radius, confidence floor, approval rules | Python |
| Memory | What fixed what, per customer | Local store + Amazon Bedrock AgentCore Memory |
| Event log and state | Append-only timeline and audit trail; source of all metrics | DynamoDB (SQLite locally) |
| Dashboard UI | Approval queue, KPIs, timeline, audit, customer report | Static page served by the API |
| Frontier Agent (optional) | AWS DevOps Agent triggered in parallel through its webhook; results not consumed | AWS DevOps Agent |
| Cross-account access | Separate read and write roles per customer, ExternalId | IAM, STS |

## 4. Agent design

| Agent | Input | Output (typed) | Tools |
|---|---|---|---|
| Triage | Alert | severity, category, summary | none |
| Investigator | Alert, triage, memory hit | root cause, evidence, confidence | get_metrics, get_logs, get_recent_deployments (read-only) |
| Remediator | Root cause, evidence | ONE of restart_service, scale_out, rollback_deployment, escalate | none: it cannot execute anything |
| Reporter | Final incident record | customer-facing summary | none |

The workflow, not the agents, executes fixes. If a model call fails, the step falls back to deterministic
rules and records an error event, so an incident is never lost to an LLM outage.

## 5. Security and tenancy

| Control | How |
|---|---|
| Least privilege | Agents hold no write tools. `noc-read` cannot change anything. `noc-write` allows only `ecs:UpdateService` on the one service plus scoped `iam:PassRole` |
| Confused deputy | Every cross-account role requires a per-customer ExternalId |
| Allow-list | Only three executable actions. Anything else escalates to a human |
| Blast radius | A fix must target the alerting resource, or policy blocks it |
| Human approval | Required for every write. Optional auto-approve only for opted-in customers and low-risk actions; rollback never auto-approves |
| One-time approval | Approval is claimed atomically, so a double click cannot run a fix twice |
| Verification | After a fix the alarm is polled; if it still fires the incident escalates |
| Audit | Every decision, tool call, approval and execution is an event with actor and timestamp |
| API | Optional API key; health check exempt |

## 6. Scalability and reproducibility

A new customer is onboarded by deploying one stack (roles, alarms, forwarder) and registering the role ARNs
with `PUT /api/customers/{id}`. The control plane is customer-agnostic: tenancy is the customer id carried by
every incident and the role it assumes. Whole system is CDK (`infra/`). *(not yet verified on AWS)*

## 7. Observability

Every step is a timed event. The dashboard API derives all KPIs from incident timestamps and events:
MTTD, MTTR (including the human approval wait), agent time (excluding it), time saved against a
baseline, automation rate, SLA compliance, memory-assisted rate, per-agent step latency, by severity,
category, action and customer. Metric definitions are in `backend/src/noc/analytics.py`. Responses carry
`data_source` (`simulated` or `live`) so simulated numbers are never presented as real impact.

## 8. Results (fill from real runs)

| Fault | Fix | Manual baseline (min, measured) | With agent MTTR (s) | Agent time (s) | Approval wait (s) |
|---|---|---|---|---|---|
| Memory leak | restart | TODO | TODO | TODO | TODO |
| Traffic spike | scale out | TODO | TODO | TODO | TODO |
| Bad deploy | rollback | TODO | TODO | TODO | TODO |

Method: time a person doing each fix by hand (record with `scripts/measure.py --baseline`), then run the
agent several times (`scripts/inject.py` plus `scripts/measure.py --live`).

## 9. Limitations and next steps

| Item | Detail |
|---|---|
| ECS only | Other resource types (EC2, RDS, Lambda) are not supported yet |
| State | DynamoDB survives redeploys, but approval claims use an in-process lock, so run one API task; analytics scans the whole event partition |
| HTTP | The ALB is HTTP; production needs an ACM certificate and HTTPS |
| Agent quality | Needs evaluation on real, messier incidents than the three demo faults |
| Frontier Agents | The DevOps Agent is only triggered (webhook); the docs describe no way to fetch its result, so we do not consume it. Kiro and the Security Agent are not integrated. Never run against the real service |
| UI | A single static page; checked in a headless DOM, not in a real browser |
