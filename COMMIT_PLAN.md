# Commit plan: 25 commits

Rules: commits are authored by the configured git identity only (no co-author trailer). After each commit,
push to `origin main`. Commits 1 to 5 go out first, 5 minutes apart. Commits 6 to 25 follow later.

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
| 13 | feat(backend): add HTTP API | `backend/src/noc/api/__init__.py`, `app.py` |
| 14 | test(backend): add workflow and analytics tests | `backend/tests/conftest.py`, `test_workflow.py`, `test_analytics.py` |
| 15 | test(backend): add API and Bedrock-mode tests | `backend/tests/test_api.py`, `test_bedrock_mode.py` |
| 16 | feat(backend): add AWS-backed target | `backend/src/noc/targets/aws.py`, `factory.py` |
| 17 | test(backend): add AWS target and fault-injector tests | `backend/tests/test_aws_target.py`, `test_scripts.py` |
| 18 | feat(backend): add AgentCore memory adapter and runtime entrypoint | `backend/src/noc/memory_agentcore.py`, `backend/agentcore_app.py` |
| 19 | build(backend): add Dockerfile, README and AWS setup guide | `backend/Dockerfile`, `backend/.dockerignore`, `backend/README.md`, `backend/docs/aws-setup.md` |
| 20 | feat(sample-app): add customer workload with real faults | `sample-app/app.py`, `sample-app/Dockerfile` |
| 21 | feat(infra): add customer stack and alarm forwarder | `infra/stacks/__init__.py`, `customer.py`, `infra/lambda/forwarder.py`, `infra/requirements.txt`, `infra/cdk.json`, `infra/.gitignore` |
| 22 | feat(infra): add MSP stack and CDK app | `infra/stacks/msp.py`, `infra/app.py` |
| 23 | test(infra): add stack and forwarder tests | `infra/tests/test_stacks.py`, `test_forwarder.py` |
| 24 | feat(scripts): add fault injection, measurement and setup scripts | `scripts/*.py` |
| 25 | docs: add HLD, architecture diagram, deploy, demo and submission drafts | `docs/*` |

## Schedule

| Batch | Commits | Timing |
|---|---|---|
| First | 1 to 5 | One every 5 minutes, each pushed right after it is committed |
| Later | 6 to 25 | Not scheduled yet |

## Before the repo goes to judges

The Devpost repo must be **private** and shared with `testing@devpost.com` and `aws-msp@amazon.com`. Check the
repository visibility on GitHub.
