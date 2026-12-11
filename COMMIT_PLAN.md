# Commit plan: 36 commits

Rules: commits are authored by the configured git identity only (no co-author trailer). After each commit,
push to `origin main`. Commits 1 to 19 are pushed. Commits 20 to 30 can go out now (Next.js frontend at 26 to 29, built-in console refresh at 30). Commits 31 to 36 are gated on real milestones (see the second table).

Each file appears in exactly one commit. Early commits are not independently runnable (for example
`config.py` already contains settings that later commits use); the final commit is the tested state.

| # | Commit message | Files |
|---|---|---|
| 1 | docs: add hackathon overview, build plan and commit plan | `overview.md`, `plan.md`, `COMMIT_PLAN.md`, `.gitignore` |
| 2 | chore(backend): scaffold Python project and settings | `backend/pyproject.toml`, `backend/.gitignore`, `backend/src/noc/__init__.py`, `backend/src/noc/config.py` |
| 3 | feat(backend): add domain models and action allow-list | `backend/src/noc/models.py` |
| 4 | feat(backend): add SQLite store for incidents, events and memory | `backend/src/noc/store.py` |
| 5 | feat(backend): add tenant seed data and event recorder | `backend/src/noc/seed.py`, `backend/src/noc/recorder.py` |
| 6 | feat(backend): add incident memory | `backend/src/noc/memory.py` |
| 7 | feat(backend): add policy engine | `backend/src/noc/policy.py` |
| 8 | feat(backend): add target interface and simulated environments | `backend/src/noc/targets/__init__.py`, `base.py`, `simulated.py` |
| 9 | feat(backend): add read-only agent toolbox | `backend/src/noc/agents/__init__.py`, `toolbox.py` |
| 10 | feat(backend): add Strands agents runtime with rule-based fallback | `backend/src/noc/agents/runtime.py` |
| 11 | feat(backend): add incident workflow with approval gate | `backend/src/noc/workflow.py` |
| 12 | feat(backend): add dashboard analytics | `backend/src/noc/analytics.py` |
| 13 | feat(backend): add HTTP API and dashboard UI | `backend/src/noc/api/__init__.py`, `app.py`, `ui/index.html` |
| 14 | test(backend): add workflow and analytics tests | `backend/tests/conftest.py`, `test_workflow.py`, `test_analytics.py` |
| 15 | test(backend): add API and Bedrock-mode tests | `backend/tests/test_api.py`, `test_bedrock_mode.py` |
| 16 | feat(backend): add AWS-backed target and DynamoDB store | `backend/src/noc/targets/aws.py`, `factory.py`, `backend/src/noc/store_dynamodb.py`, `store_factory.py` |
| 17 | test(backend): add AWS target, DynamoDB, DevOps Agent, AgentCore entrypoint and script tests | `backend/tests/test_aws_target.py`, `test_dynamo_store.py`, `test_devops_agent.py`, `test_agentcore_app.py`, `test_preflight_smoke.py`, `test_measurement_tools.py`, `test_scripts.py` |
| 18 | feat(backend): add AgentCore memory adapter, DevOps Agent trigger and runtime entrypoint | `backend/src/noc/memory_agentcore.py`, `devops_agent.py`, `backend/agentcore_app.py` |
| 19 | build(backend): add Dockerfile, requirements, README and AWS setup guide | `backend/Dockerfile`, `backend/.dockerignore`, `backend/requirements-agentcore.txt`, `backend/pyproject.toml` (adds moto to dev extras), `backend/README.md`, `backend/docs/aws-setup.md` |
| 20 | feat(sample-app): add customer workload with real faults | `sample-app/app.py`, `sample-app/Dockerfile` |
| 21 | feat(infra): add customer stack and alarm forwarder | `infra/stacks/__init__.py`, `customer.py`, `infra/lambda/forwarder.py`, `infra/requirements.txt`, `infra/cdk.json`, `infra/.gitignore` |
| 22 | feat(infra): add MSP stack, frontend stack and CDK app | `infra/stacks/msp.py`, `infra/stacks/frontend.py`, `infra/app.py` |
| 23 | test(infra): add stack, frontend stack, amd64 and forwarder tests | `infra/tests/test_stacks.py`, `test_frontend_stack.py`, `test_forwarder.py` |
| 24 | feat(scripts): add pre-flight, smoke, register, deploy, dev and e2e runners, submission-table, fault injection, measurement, evaluation and demo scripts | `scripts/*.py`, `scripts/deploy.sh`, `scripts/dev.sh`, `scripts/e2e_local.sh`, `backend/tests/test_measurement_tools.py` (tests for register and submission-table scripts, added after commit 17) |
| 25 | docs: add root README, CI workflow, HLD, architecture diagram, deploy, demo and submission drafts | `README.md`, `.gitignore` (adds .external_ids/), `.github/workflows/ci.yml`, `docs/*` (including `architecture.svg`) |

## Schedule

| Batch | Commits | Timing |
|---|---|---|
| First | 1 to 5 | One every 5 minutes, each pushed right after it is committed |
| Later | 6 to 25 | Not scheduled yet |

## Before the repo goes to judges

The Devpost repo must be **private** and shared with `testing@devpost.com` and `aws-msp@amazon.com`. Check the
repository visibility on GitHub.
| 26 | feat(frontend): scaffold Next.js app, config and design system | `frontend/package.json`, `frontend/package-lock.json`, `frontend/tsconfig.json`, `frontend/next.config.ts`, `frontend/.gitignore`, `frontend/.dockerignore`, `frontend/Dockerfile`, `frontend/.env.example`, `frontend/src/app/layout.tsx`, `frontend/src/app/globals.css` |
| 27 | feat(frontend): add typed API client, same-origin proxy and live data hook | `frontend/src/lib/types.ts`, `format.ts`, `api.ts`, `useDashboard.ts`, `content.ts`, `contract.json`, `frontend/src/app/api/[...path]/route.ts` |
| 28 | feat(frontend): add dashboard, approval dialog and project sections | `frontend/src/components/*` (Icon, Header, Hero, Dashboard, DecisionDialog, Project, Console), `frontend/src/app/page.tsx` |
| 29 | test: add frontend unit, end-to-end and backend contract tests and frontend README | `frontend/tests/*.test.mjs`, `frontend/tests/e2e/approve-flow.mjs`, `backend/tests/test_frontend_contract.py`, `frontend/README.md` |
| 30 | feat(ui): refresh the built-in fallback console and guard all its assets | `backend/src/noc/api/ui/index.html` (modified), `styles.css`, `icons.js`, `content.js`, `app.js`, `backend/tests/test_api.py` (modified: scans every asset) |

## After 25 and the UI: gated commits (31 to 36)

These are real follow-up work, not padding. Each one waits for the thing it records, so none can be committed early without being untrue.

| # | Commit message | Files | Gate: do not commit until |
|---|---|---|---|
| 31 | chore: rename project to the chosen name across API, UI, README and docs | `README.md`, `docs/*`, `backend/src/noc/api/*`, `frontend/src/*`, built-in console files | You pick a name |
| 32 | fix(aws): fixes found by the first real smoke test | whatever breaks (roles, alarms, forwarder, model id) | `scripts/deploy.sh` and `scripts/smoke_aws.py` have run on real AWS |
| 33 | docs: record verified AWS service status and deploy outputs | `docs/DEPLOY.md`, `docs/SUBMISSION.md`, `frontend/src/lib/content.ts` and built-in `content.js` status tables | Each service is confirmed deployed or confirmed not |
| 34 | docs: add manually timed baselines and measured results | `docs/RESULTS.md` (generated by `scripts/submission_table.py`) | At least 3 live incidents resolved and baselines timed with `baseline_timer.py` |
| 35 | docs: finalise Devpost text, demo script and video link | `docs/SUBMISSION.md`, `docs/DEMO.md` | **Dropped:** the project is not being submitted |
| 36 | chore: final submission checks | `plan.md`, `COMMIT_PLAN.md`, `.github/workflows/ci.yml` if needed | **Dropped:** the project is not being submitted |

## After 30: new work (not submitting to the hackathon)

| # | Commit message | Files |
|---|---|---|
| 37 | fix(ci): stop the end-to-end cleanup failing the run | `scripts/e2e_local.sh` |
| 38 | feat(frontend): add landing page, /app dashboard and square design | `frontend/` |
| 39 | docs: add local demo walkthrough and what is left to README | `README.md`, `docs/DEMO.md` |
| 40 | docs: update commit plan | `COMMIT_PLAN.md` |

Rows 31 (rename) is already inside earlier commits. Rows 32 to 34 stay on hold until a real deployment exists.
Rows 35 and 36 were submission steps and are dropped.
