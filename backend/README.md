# Nocturne: backend (AI NOC Agent)

Autonomous incident response for an MSP. Alert in, triage, memory recall, root cause, proposed fix, policy check, **human approval**, execute, verify, report, learn.

## Run

```bash
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m pytest -q                                   # 85 tests: offline + moto AWS emulator
.venv/bin/uvicorn noc.api.app:app --app-dir src --port 8000     # API + simulator
```

Fire a fault and walk it through:

```bash
curl -X POST localhost:8000/api/sim/faults -H 'content-type: application/json' \
  -d '{"customer_id":"acme-retail","fault":"bad_deploy"}'        # memory_leak | traffic_spike | bad_deploy
curl "localhost:8000/api/incidents?status=awaiting_approval"
curl -X POST localhost:8000/api/incidents/<id>/approve -H 'content-type: application/json' -d '{"approver":"you"}'
curl localhost:8000/api/metrics/summary
```

## Modes

| Setting | Values | Meaning |
|---|---|---|
| `NOC_TARGET` | `sim` (default), `aws` | Simulated environments or the real AWS target |
| `NOC_AGENT_MODE` | `offline` (default), `bedrock` | `offline` = deterministic rules, no AWS. `bedrock` = Strands agents on Amazon Bedrock. A failed model call falls back to rules and records an `error` event. |
| `NOC_MODEL_ID` | Bedrock model id | Default is a placeholder, **verify it is enabled in your account/region**. |
| `NOC_AUTO_APPROVE` | `0` (default), `1` | Auto-approval only for opted-in customers and low-risk actions. Rollback always needs a human. |
| `NOC_API_KEY` | any string | If set, every request needs an `X-API-Key` header. |
| `NOC_DB_PATH` | path | SQLite file (default `noc.db`). |
| `NOC_STORE` | `sqlite` (default), `dynamodb` | `dynamodb` also needs `NOC_DDB_TABLE` (table with string keys `pk`, `sk`; the CDK stack creates it). |
| `NOC_DEVOPS_AGENT_WEBHOOK_URL`, `NOC_DEVOPS_AGENT_SECRET`, `NOC_DEVOPS_AGENT_AUTH` | webhook, secret, `hmac`/`bearer` | Optional: trigger the AWS DevOps Agent in parallel (`devops_agent.py`). Results are not consumed. Untested against the real service. |

## Layout

| File | Role |
|---|---|
| `models.py` | Incident, Event, Customer, Baseline, and the action allow-list |
| `workflow.py` | The state machine, including the approval gate |
| `agents/runtime.py` | Triage, Investigator, Remediator, Reporter (Strands + offline) |
| `agents/toolbox.py` | Read-only tools. Agents have **no write tools** |
| `policy.py` | Allow-list, blast-radius check, confidence floor, auto-approve rules |
| `recorder.py` | Every step becomes a timed, append-only event |
| `memory.py`, `memory_agentcore.py` | Past incidents and what fixed them; the adapter also writes/reads AgentCore Memory (best-effort) |
| `store.py`, `store_dynamodb.py`, `store_factory.py` | SQLite store and the DynamoDB production store (same method surface); `NOC_STORE` picks one |
| `devops_agent.py` | Optional: trigger the AWS DevOps Agent through its webhook, in parallel |
| `api/ui/index.html` | Dashboard UI served at `/` (single page, no build step) |
| `analytics.py` | All dashboard metrics, derived from incidents and events |
| `targets/` | `Target` interface, `SimulatedTarget`, and `AwsTarget` (CloudWatch + ECS via cross-account roles; setup in `docs/aws-setup.md`) |
| `api/app.py` | HTTP contract for the dashboard |
| `agentcore_app.py` | Bedrock AgentCore Runtime entrypoint |

## How tracking works

Nothing is tracked anywhere except two places: incident timestamps and the `events` table.

| Incident timestamp | Set when |
|---|---|
| `detected_at` | the alarm fired (from the alert) |
| `created_at` | we ingested it |
| `triaged_at`, `proposed_at`, `approved_at`, `resolved_at` | each stage completes |

Each event records `kind`, `actor` (agent name, `human:<who>`, `policy`, `executor`), `summary`, `data`, `duration_ms`. The timeline, the audit trail (`/api/incidents/{id}` → `audit`) and every metric come from these.

## Dashboard contract

| Endpoint | Powers |
|---|---|
| `GET /api/metrics/summary?customer_id=&hours=` | KPI tiles: counts, MTTR (mean, median, p90), agent time vs approval wait, MTTD, baseline, time saved, estimated cost avoided, automation rate, SLA compliance, memory-assisted %, verified-fix rate, breakdowns by severity, category, action and customer, per-agent step latency |
| `GET /api/metrics/timeseries?hours=&bucket_minutes=` | Incidents and MTTR trend chart |
| `GET /api/incidents?status=&customer_id=` | Incident list, and the approval queue (`status=awaiting_approval`) |
| `GET /api/incidents/{id}` | Detail: incident, full timeline, audit trail, durations |
| `POST /api/incidents/{id}/approve` (returns 202 `executing`, then poll) and `/reject` | Approval buttons |
| `GET /api/events?after_id=` | Live feed (poll with the last id seen) |
| `GET /api/customers/{id}/report` | Customer-facing outcomes report (the Track 2 angle) |
| `POST /api/baselines` | Record a manual resolution time (measurement phase) |

Metric definitions are in the docstring of `analytics.py`. MTTR **includes** the human approval wait. `agent_time` excludes it, and both are shown.

## `data_source` label

Responses carry `"data_source": "simulated" | "live"`. Simulated incidents resolve in about a second, so time-saved and cost figures from them are **not real impact**. The dashboard must show this label. Real numbers come from live runs plus measured manual baselines (`POST /api/baselines`).

## Not done yet

| Item | Status |
|---|---|
| Anything on real AWS | **Nothing has run on real AWS.** The target, DynamoDB store, memory adapter, CDK stacks and DevOps Agent trigger are tested on emulators, stubs or `cdk synth` only |
| Bedrock mode against a real model | wiring and fallback tested, no real model call made; the default model id is a placeholder |
| AgentCore Runtime | entrypoint written (`agentcore_app.py`), not deployed |
| DevOps Agent | only triggered through its webhook; the docs describe no way to fetch its result, so it is not consumed. Kiro and the Security Agent are not integrated |
| Dashboard UI | built and checked in a headless DOM, not in a real browser |
| Docker images | never built (daemon was off); CDK builds them at deploy time |
| Multi-task API | approval claims use an in-process lock, so run one API task |
