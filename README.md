# Nocturne: AI NOC Agent

<p align="center"><img src="docs/images/banner.svg" alt="Nocturne: the night shift your NOC never had" width="100%"></p>

<p align="center">
<a href="#run-it-locally-no-aws-no-docker">Run it</a> ·
<a href="#how-it-works">How it works</a> ·
<a href="#architecture">Architecture</a> ·
<a href="#whats-built">What's built</a> ·
<a href="#whats-left">What's left</a>
</p>

Nocturne is an AI NOC agent for managed service providers. Agents investigate every alarm and propose one safe fix, a
named person approves it, and every step is verified and recorded.

**Stack:** Strands Agents · Amazon Bedrock · AgentCore · FastAPI · Next.js · AWS CDK

> [!NOTE]
> A working prototype that runs and is tested **offline, with simulated data**. It has never been deployed to AWS or run
> against a real Bedrock model, so it has no measured results. It was started for the AWS MSP AI hackathon (Track 1) and
> not submitted.

## Screenshots

All numbers shown are **simulated** and are not real impact.

![Dashboard overview](docs/images/dashboard.png)

| Approval queue | Landing page |
|---|---|
| ![Approvals](docs/images/approvals.png) | ![Landing page](docs/images/landing.png) |

## How it works

![Incident lifecycle](docs/images/lifecycle.svg)

1. An alarm from a customer AWS account reaches one control plane.
2. Strands agents triage it, investigate with **read-only** tools and recall similar past incidents.
3. They propose **one** fix from an allow-list: restart, scale out or roll back.
4. A named person approves or rejects.
5. A narrow cross-account role runs the fix. The system checks the alarm cleared, and escalates if it did not.
6. A plain-language report is written and the outcome is remembered.

## Architecture

![Architecture](docs/architecture.svg)

This is the designed deployment. Locally, the same API runs with a simulator and SQLite instead of AWS.

### Incident states

```mermaid
stateDiagram-v2
    [*] --> received
    received --> investigating
    investigating --> awaiting_approval: fix proposed
    investigating --> escalated: no safe fix
    awaiting_approval --> executing: approved
    awaiting_approval --> rejected: rejected
    executing --> resolved: alarm cleared
    executing --> escalated: fix or check failed
```

## Run it locally (no AWS, no Docker)

You need Python 3.12 with [uv](https://docs.astral.sh/uv/), and Node 22 or newer.

```bash
(cd backend && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]")
(cd frontend && npm install)
scripts/dev.sh
```

| URL | What |
|---|---|
| http://localhost:3000 | Landing page |
| http://localhost:3000/app | Dashboard: Overview, Approvals, Incidents, Customers, Reports, Simulator, Settings |
| http://localhost:8000/ui/ | Smaller built-in console, no Node needed |

Open **Simulator**, break a service, then approve the proposed fix under **Approvals**.

## Demo it in 3 minutes (works today, simulated data)

Run `scripts/dev.sh`, then follow the local walkthrough in [`docs/DEMO.md`](docs/DEMO.md).

| Fault in **Simulator** | Proposed fix | Result after you approve |
|---|---|---|
| `bad_deploy` | roll back deployment | resolved and verified |
| `memory_leak` | restart service | resolved and verified |
| `traffic_spike` | scale out | resolved and verified |

### Still needed for a complete (real) demo

| Order | Task | Why |
|---|---|---|
| 1 | AWS account, Bedrock model access, Docker | Nothing below can start without them |
| 2 | `scripts/preflight.py`, then `scripts/deploy.sh` | Puts the API, dashboard and a sample customer on AWS |
| 3 | `scripts/smoke_aws.py`, then fix what breaks | The AWS code has never run against real services |
| 4 | Inject a real fault (`scripts/inject.py`) and approve the fix | Shows a real alarm, real agents and a real recovery |
| 5 | Time the same fixes by hand and measure (`scripts/measure.py`) | The only honest source of impact numbers |
| 6 | Record the video with `data_source: live` | Simulated numbers must not be shown as impact |

## What's built

| Part | State |
|---|---|
| Incident workflow, four agents, rule-based fallback | Done, tested offline |
| Safety: read-only tools, 3-action allow-list, blast radius, one-time approval, verify and escalate | Done, tested offline |
| Audit trail, KPIs, per-customer outcomes report, HTTP API | Done, tested offline |
| Next.js landing page and dashboard | Done, tested end to end in headless Chrome |
| AWS target, DynamoDB store, AgentCore Memory adapter, AgentCore Runtime entrypoint | Written, tested only on an emulator or stubs |
| AWS DevOps Agent trigger | Written to the documented contract, untested against the service |
| CDK stacks: customer account, control plane, frontend | Synthesize and pass template tests, never deployed |
| Sample customer app with real faults, operator scripts, CI workflow | Done; the scripts that need AWS have not run there |

## What's left

| Task | Needs |
|---|---|
| Deploy the CDK stacks (`scripts/deploy.sh`) | AWS account and credentials, Docker |
| Enable a Bedrock model and set its id (the default is a placeholder) | Bedrock access in your region |
| Build the three Docker images (never built) | Docker |
| Run `scripts/smoke_aws.py`, inject real faults, fix what breaks | The deployment |
| Confirm AgentCore Memory, AgentCore Runtime and DevOps Agent against the real services | The deployment |
| Measure against manually timed baselines (`scripts/baseline_timer.py`, `scripts/measure.py`) | The deployment |
| Replace the TODOs in `docs/HLD.md` and `docs/SUBMISSION.md` | The measurements |
| HTTPS and user sign-in for the dashboard (today: one shared API key) | A domain, a certificate, auth work |
| Run more than one API task (approval locking is in-process) | A database-level lock |
| Check the name "Nocturne" for trademark and domain conflicts | Before any public launch |

## Tests

```bash
(cd backend && .venv/bin/python -m pytest -q)   # 87 tests
(cd infra && .venv/bin/python -m pytest -q)     # 16 tests; install infra/requirements.txt into infra/.venv first
(cd frontend && npm test)                       # 9 tests
scripts/e2e_local.sh                            # 15 browser checks; needs Chrome
```

`frontend/src/lib/contract.json` lists the fields the UI reads, and `backend/tests/test_frontend_contract.py` fails if
the API stops returning one.

## Safety model

Agents hold no write tools. Only the workflow runs fixes, only after the policy check and human approval, with a
separate write role per customer that requires an ExternalId. Anything outside the three actions goes to a person.
A failed fix, a failed check or a model outage also ends with a person.

## Layout

| Path | What |
|---|---|
| `backend/` | Workflow, agents, policy, analytics, API. See `backend/README.md` |
| `frontend/` | Next.js landing page and dashboard. See `frontend/README.md` |
| `infra/` | CDK stacks |
| `sample-app/` | Customer workload with a memory leak, CPU load and a bad release |
| `scripts/` | Local runners, deploy, smoke test, fault injection, measurement |
| `docs/` | `HLD.md`, `DEPLOY.md`, `DEMO.md`, `SUBMISSION.md`, diagram |
