# Nocturne: AI NOC Agent

Autonomous incident response for MSPs, built for the AWS MSP AI hackathon (Track 1: Run Your MSP Better).

Alarms from many customer AWS accounts reach one control plane. Strands agents on Amazon Bedrock triage the
incident, investigate with **read-only** tools, recall similar past incidents, and propose **one** fix from an
allow-list (restart, scale out, roll back). A human approves. The fix runs with a narrow cross-account role, the
system verifies the alarm cleared (and escalates if not), writes a plain-language report, and remembers the outcome.
Every step is an audited, timed event, and all KPIs are derived from that log.

![architecture](docs/architecture.svg)

## Status (read this first)

| Area | State |
|---|---|
| Backend, agents, approval gate, policy, tracking, analytics, API | Built; 103 automated tests (87 backend, 16 infra), offline; CI workflow included |
| Product UI (`frontend/`, Next.js) | Built; 9 unit tests, type-checked, production build passes, and a 13-check end-to-end run (API + frontend + real headless Chrome) passes. CDK stack written, never deployed. See `frontend/README.md` |
| Built-in console (`backend/src/noc/api/ui/`) | Smaller fallback served by the API at `/ui/`, no Node needed |
| AWS target, DynamoDB store, AgentCore Memory adapter, DevOps Agent trigger | Written; tested on the moto emulator, with stubs or against the documented contract only |
| CDK stacks (customer account, MSP control plane) | Synthesize and pass template tests; **never deployed** |
| Real Bedrock model, real AWS account | **Not run yet.** The default model id is a placeholder |
| Docker images | Never built; the wheel they install from is verified |
| Measured results | None yet. `docs/HLD.md` and `docs/SUBMISSION.md` have TODOs where real numbers go |

## Run it locally (no AWS, no Docker)

```bash
scripts/dev.sh              # Python API (simulator) + Next.js dev server; open http://localhost:3000
scripts/e2e_local.sh        # boots both, drives a real headless Chrome through the whole approval flow (13 checks)
```

Backend and frontend are kept in step by a contract: `frontend/src/lib/contract.json` lists the fields the UI reads, and
`backend/tests/test_frontend_contract.py` fails if the real API stops returning any of them.

Simulator numbers are not real impact: the API and UI label them `simulated`.

## Run it locally (no AWS needed)

```bash
cd backend
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q
.venv/bin/uvicorn noc.api.app:app --app-dir src --port 8000      # open http://localhost:8000
```

Click a demo fault, approve the proposed fix, and watch the timeline, audit trail and customer report.

## Layout

| Path | What |
|---|---|
| `backend/` | The product: workflow, agents, policy, tracking, analytics, API and UI. See `backend/README.md` |
| `sample-app/` | Customer workload with real faults (memory leak, CPU load, bad release) |
| `infra/` | CDK: customer stack (service, alarms, forwarder, roles) and MSP stack (API, DynamoDB) |
| `scripts/` | `preflight.py`, `smoke_aws.py`, `inject.py`, `measure.py`, `baseline_timer.py`, `eval_agents.py`, `demo_run.py`, setup helpers |
| `docs/` | `HLD.md`, `DEPLOY.md`, `DEMO.md`, `SUBMISSION.md`, architecture diagram |
| `plan.md`, `COMMIT_PLAN.md` | Build plan with progress tracker, and the commit plan |

## Deploy to AWS

Follow `docs/DEPLOY.md`. Short version: `python scripts/preflight.py`, deploy the CDK stacks, register the
customers, run `python scripts/smoke_aws.py`, then inject real faults with `scripts/inject.py`.

## Safety model

Agents hold no write tools. Only the workflow executes fixes, only after policy and human approval, with a separate
narrow write role per customer (ExternalId required). Anything outside the three allowed actions escalates to a human.
A failed fix, a failed verification and a model outage all end in a human's hands, not in silence.
