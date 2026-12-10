# AI NOC Agent: Architecture and Build Plan

Hackathon: AWS MSP AI (see `overview.md`). Submit under **Track 1: Run Your MSP Better**. The customer outcomes report shows the Track 2 angle in the demo.

Deadline: 11 Dec 2026, 20:00 UTC.

## Progress tracker (updated 10 Dec 2026)

Overall: about **70% done**. Everything that can be written and checked without AWS access now exists. **Nothing has been deployed or run on real AWS**, so every item that needs a live system is still open. Deadline: 11 Dec 2026, 20:00 UTC.

Rough weighting: backend core 35%, AWS integration and deployment 25%, UI 10%, measurement 5%, Frontier Agents 5%, submission pack 20%.

### By phase

| Phase | Status | Done | Left |
|---|---|---|---|
| 0. Pre-flight | **Mostly yours to do; blocks everything** | `scripts/preflight.py` reports exactly which prerequisite fails and how to fix it (run here: credentials missing; node, npx, uv, docker CLI present) | Eligibility (MSP or APN), $200 credits, private repo shared with `testing@devpost.com` and `aws-msp@amazon.com`, AWS CLI and credentials, Bedrock model access, Docker daemon running for deploy |
| 1. Target environment | Written, not deployed | Simulator; `targets/aws.py`; sample app with real faults; CDK customer stack (service, alarms, forwarder, roles); `scripts/inject.py` | Deploy, run the faults for real, fix whatever breaks |
| 2. Event pipeline and state | Written, not deployed | Ingest API; alarm to EventBridge to Lambda forwarder; **DynamoDB store** (`store_dynamodb.py`, runs the whole workflow and analytics suites on both stores) and its CDK table | Deploy and confirm an alarm reaches the API |
| 3. Core agents | Done offline, unproven on Bedrock | 4 agents, Strands wiring, read-only tools, fallback on model failure; `scripts/eval_agents.py` scores 6 scenarios incl. 2 misleading (offline rules 6/6, which only validates the rules); `scripts/smoke_aws.py --check-model` checks the model id | Run both against a real Bedrock model and read the result |
| 4. Control and safety | Done | Approval gate, policy engine, allow-list, atomic one-time approval, async execute and verify, escalation on failure, audit trail | Confirm the IAM roles work in a real account |
| 5. Memory, multi-tenant and AgentCore Runtime | Written, not deployed | Local memory; AgentCore Memory adapter (stub-tested); `scripts/create_agentcore_memory.py`; per-customer roles; **AgentCore Runtime entrypoint tested through its real `/ping` and `/invocations` contract locally, clean errors on bad input, deploy route documented that needs no local Docker** | Create the memory, deploy the runtime, confirm on real AgentCore |
| 6. Frontier Agents | Partly done | **DevOps Agent trigger** (`devops_agent.py`): signed webhook per the AWS docs, best-effort, tested with a fake transport | Create an Agent Space and webhook, test for real. Results cannot be fetched (docs describe no API), so it is not consumed. Kiro and Security Agent not integrated |
| 7. Hosting and UI | Written, not deployed | MSP CDK stack (API on Fargate + ALB, DynamoDB, task role, **optional HTTPS via ACM certificate**); backend wheel builds and runs from a clean venv with the UI included (the Docker build's critical step, verified without Docker); **Next.js product UI in `frontend/`** (landing, approval queue with a named-approver dialog, KPIs, timeline, audit, customer report, tracks, build overview, honest service status) proxying to the API; plus a smaller built-in console at `/ui/` as a Node-free fallback; Next.js UI checked end to end in real headless Chrome | Deploy the frontend (Amplify or ECS, untested); Safari/Firefox; HTTPS |
| 8. Measurement | Tools ready, no data | `scripts/measure.py`, `scripts/baseline_timer.py` (stopwatch for manual fixes), baselines endpoint, `scripts/inject.py`, `scripts/demo_run.py` for rehearsal | Time manual fixes, run each fault with the agent several times on live AWS |
| 9. Submission pack | Drafts written | `docs/HLD.md`, `docs/architecture.mmd` and **`docs/architecture.svg`** (exported image), `docs/DEPLOY.md`, `docs/DEMO.md`, `docs/SUBMISSION.md` | Fill every TODO with real numbers, record and upload the video, submit |

### By deliverable

| Devpost requirement | Status |
|---|---|
| Track selection | Decided: Track 1 |
| AWS AI service used | Code uses Bedrock, Strands, AgentCore Memory; none run on AWS yet |
| Text description | Draft in `docs/SUBMISSION.md`, results are TODOs |
| Deployed public URL | Not started (stacks written, not deployed) |
| Code repo (private, shared with both emails) | Pushed to GitHub in batches (see `COMMIT_PLAN.md`); root `README.md` written; visibility and sharing not checked |
| Demo video (about 3 minutes, public) | Script in `docs/DEMO.md`, not recorded |
| Architecture diagram | **Done**: `docs/architecture.svg` (source `architecture.mmd`) |
| HLD doc | Draft in `docs/HLD.md`, results section is TODO |

### What exists and how it was checked

| Area | Where | Verified how |
|---|---|---|
| Backend (models, workflow, agents, policy, tracking, analytics, API) | `backend/src/noc/` | 87 tests, offline (incl. a contract test against the frontend); agent prompts hardened against instructions injected via logs (tested); workflow and analytics suites run on SQLite and DynamoDB (moto) |
| AgentCore Runtime entrypoint | `backend/agentcore_app.py` | via `/ping` and `/invocations` locally (3 tests); not deployed |
| Backend packaging | `backend/pyproject.toml` | wheel built, installed in a clean venv, API and UI served from it |
| Pre-flight, smoke, register and one-command deploy tools | `scripts/preflight.py`, `smoke_aws.py`, `register_from_stacks.py` (reads CloudFormation outputs), `submission_table.py` (Devpost results table; refuses simulated data, estimated baselines or fewer than 3 resolved incidents), `deploy.sh` (chains pre-flight, deploy, register, smoke; syntax-checked only) | against moto and a local stack; real run needs credentials |
| AWS target | `targets/aws.py` | moto emulator only |
| DynamoDB store | `store_dynamodb.py` | moto emulator only |
| AgentCore Memory adapter | `memory_agentcore.py` | stub client only |
| DevOps Agent trigger | `devops_agent.py` | fake transport; request format checked against the AWS docs |
| Next.js frontend | `frontend/` | strict type check, production build, 9 tests (proxy, formatting, no raw-HTML APIs); standalone server run as the container would; `scripts/e2e_local.sh`: API + frontend + real headless Chrome, 13 checks (approve dialog, audit actor, verified fix, report, markup rendered as text) |
| Built-in console | `backend/src/noc/api/ui/` | jsdom against a live local server (8 checks) and real Chrome screenshots |
| Sample app | `sample-app/app.py` | run locally: endpoints, real leak growth, metric lines |
| CDK stacks | `infra/` | `cdk synth` succeeds (4 stacks incl. the Next.js frontend), 16 tests on the templates, every image pinned to linux/amd64 (incl. optional HTTPS, API key generated in Secrets Manager and never in the template) |
| Alert forwarder Lambda | `infra/lambda/forwarder.py` | 2 unit tests |
| Scripts | `scripts/` | `measure.py` against a local server; `inject.py` bad-deploy logic on moto |
| Diagram | `docs/architecture.svg` | rendered and inspected |

### Known gaps and risks

| Item | Impact | Action |
|---|---|---|
| No AWS credentials or CLI on this machine | Blocks every deploy and live test | Phase 0 |
| Docker daemon was not running; the backend and sample-app images have never been built | CDK deploy builds both and could fail | Start Docker only when ready to deploy |
| Bedrock mode never run against a real model; model id is a placeholder | Agent quality unknown; wrong id silently falls back to rules | Test first thing after credentials |
| Real AWS behaviour unproven: IAM, alarm latency, ECS rollouts, DynamoDB, `inject.py` load model | The demo may need debugging | Budget real time for it |
| Simulated numbers are not real impact | Cost and time saved look inflated | UI and API show `data_source`; use live runs only |
| DevOps Agent results not retrievable | Frontier prize claim is weak | Describe it honestly as a parallel trigger |
| Eligibility unconfirmed | May rule you out | Check the Rules tab |
| One API task only | Approval claim lock is in-process | Keep desired count at 1 |
| HTTP unless a certificate is given | Not production-grade by default | Pass `-c certificate_arn` and `-c domain_name` (see `docs/DEPLOY.md`) |
| The AgentCore starter-toolkit CLI says it is no longer supported | The documented deploy commands may change | Check the new `@aws/agentcore` CLI's `--help` before deploying the runtime |
| Mermaid CLI render was blocked by a permission check | None: the SVG was drawn directly | Optional: render `architecture.mmd` at mermaid.live |

### Next steps (in order)

| # | Task | Needs |
|---|---|---|
| 1 | Phase 0: eligibility, credits, repo visibility and sharing, AWS CLI and credentials, Bedrock model enabled; then `python scripts/preflight.py` | You |
| 2 | Start Docker, bootstrap CDK, deploy per `docs/DEPLOY.md`, register customers | Credentials, Docker |
| 3 | `python scripts/smoke_aws.py --check-model`, then a real fault end to end; fix what breaks (roles, alarms, forwarder, model id) | Deployed stacks |
| 4 | Create AgentCore Memory and set `NOC_MEMORY_ID`; optionally create a DevOps Agent webhook | Credentials |
| 5 | Measure manual baselines and 3 or more agent runs per fault | Live system |
| 6 | Fill `docs/HLD.md` and `docs/SUBMISSION.md` with real numbers | Real numbers |
| 7 | Record the video, upload to YouTube, submit on Devpost | Everything above |

## Concept

An autonomous incident responder for an MSP. An alert arrives from any customer account. A supervisor agent triages it, investigates, recalls similar past incidents, proposes a fix, waits for human approval, runs the fix, verifies recovery and reports. The same data feeds a customer-facing outcomes report.

## Is it a winning idea?

Strong fit, but the idea is obvious, so execution and differentiators decide the result.

| Factor | Assessment |
|---|---|
| Fit to the brief | Excellent. Incident response is named in Track 1. |
| Originality | Weak on its own. Many entrants will build an AI incident responder. |
| What wins | Real deployment, measured numbers, production readiness. |
| Biggest risk | Short time. A broken demo or a missing deliverable costs more than a plain idea. |

Differentiators to include:

| Differentiator | Why it matters to judges |
|---|---|
| Multi-tenant: one agent works across several customer accounts via cross-account roles | Core MSP problem, shows scaling across environments |
| Memory of past incidents (AgentCore Memory) | Shows the agent learns, makes AgentCore essential |
| Approval gates, scoped permissions, audit trail | Production readiness |
| Real measured MTTR with and without the agent | Impact must be shown, not claimed |
| Customer-facing report from the same data | Track 2 angle at low cost |

## Architecture

```
                    ┌──────────────────── MSP ACCOUNT (control plane) ────────────────────┐
                    │                                                                       │
 Customer A acct    │   EventBridge (central bus)                                           │
 ┌────────────┐     │        │                                                              │
 │ Sample app │─────┼──► Ingest Lambda ──► DynamoDB (incidents, audit log)                  │
 │ CloudWatch │alarm│        │                                                              │
 │ alarms     │     │        ▼                                                              │
 └────────────┘     │   ┌─────────────── AgentCore Runtime ───────────────┐               │
 Customer B acct    │   │  Strands SUPERVISOR agent (Graph workflow)       │               │
 ┌────────────┐     │   │    ├─ Triage agent        (severity, customer)   │               │
 │ Sample app │─────┼──►│    ├─ Investigator agent  (logs, metrics, DevOps │               │
 │ CloudWatch │alarm│   │    │                       Agent as a tool)      │               │
 └────────────┘     │   │    ├─ Remediator agent    (proposes fix, Kiro PR)│               │
        ▲           │   │    ├─ Reviewer step       (Security Agent)       │               │
        │           │   │    └─ Reporter agent      (summary, customer     │               │
        │           │   │                            report)               │               │
        │           │   └───────┬──────────────┬──────────────┬────────────┘               │
        │           │           │              │              │                            │
        │           │   AgentCore         AgentCore       AgentCore                       │
        │           │   Memory            Gateway         Identity +                      │
        │           │   (past incidents)  (tool APIs)     Observability                   │
        │           │                          │                                           │
        │           │   Bedrock models         │                                           │
        │           └──────────────────────────┼───────────────────────────────────────────┘
        │                                      │
        └──── cross-account read-only role ◄───┘   (fix actions use a separate, narrow write role,
              (logs, metrics, describe)             and only after human approval)

   Web app (S3 + CloudFront + API Gateway) ──► Ops console (incident feed, approve/reject, audit trail)
                                            ──► Customer report (Quick dashboard or simple page)
```

## Components

| Component | Purpose | Service |
|---|---|---|
| Central event bus | Receives alarms from every customer account | EventBridge |
| Ingest Lambda | Normalises the alert, creates the incident record, starts the workflow | Lambda, DynamoDB |
| Supervisor | Runs the fixed incident workflow with approval gates | Strands (Graph and Agents-as-Tools) on AgentCore Runtime |
| Triage agent | Decides severity and which customer and resource are affected | Strands on Bedrock |
| Investigator agent | Reads logs and metrics, matches against memory, calls the DevOps Agent if reachable | Strands, CloudWatch Logs Insights |
| Remediator agent | Chooses one of 3 allowed fixes. Optionally asks Kiro for a code-fix PR | Strands, SSM or Lambda actions |
| Reviewer step | Security Agent reviews the proposed change (optional) | Security Agent |
| Reporter agent | Writes the incident summary and customer report data | Strands on Bedrock |
| Memory | Stores incident-to-fix history, recalled on new incidents | AgentCore Memory |
| Tool layer | Exposes each customer-account action as a governed tool | AgentCore Gateway |
| Identity | Separate credentials per customer, no shared keys | AgentCore Identity, IAM cross-account roles |
| Tracing and audit | Every agent step and tool call is recorded | AgentCore Observability, DynamoDB audit table |
| Ops console and customer report | Approve fixes, see the timeline, show outcomes | S3, CloudFront, API Gateway, Quick |
| Deployment | One-command reproducible stack | CDK plus the AgentCore CLI |

## Incident workflow (the graph)

| Step | Node | Output | Gate |
|---|---|---|---|
| 1 | Ingest | Incident record | None |
| 2 | Triage | Severity, customer, resource | None |
| 3 | Memory recall | Similar past incidents and their fixes | None |
| 4 | Investigate | Root cause with evidence | None |
| 5 | Propose fix | One action from the allowed list, plus a risk note | None |
| 6 | Security review (optional) | Pass or flag | Flag blocks the fix |
| 7 | **Human approval** | Approve or reject | **Required before any write action** |
| 8 | Execute fix | Action result | Uses the narrow write role |
| 9 | Verify | Alarm returns to OK or not | If not, escalate to a human |
| 10 | Report and learn | Summary, memory write, customer report row | None |

## Demo faults (keep to these 3)

| Fault | Fix the agent proposes |
|---|---|
| Service crashing or memory leak | Restart the service or task |
| Traffic spike, CPU at 95% | Scale out |
| Bad deployment, error rate jumps | Roll back to the last version |

## Frontier Agents and SDK usage

The DevOps Agent already does root-cause analysis, so we orchestrate it rather than replace it. The MSP control plane (multi-tenancy, approvals, audit, memory, reports) is our own code.

| Layer | Role | Technology |
|---|---|---|
| MSP control plane (our differentiator) | Routing across customers, severity and SLA logic, approval gates, audit, memory, reports | Strands supervisor on AgentCore Runtime |
| Investigation engine | Root-cause analysis in each customer environment | AWS DevOps Agent as a tool, plus our own Strands Investigator as fallback |
| Fix delivery | Turn the root cause into a code or config fix PR | Kiro autonomous agent |
| Security check | Review the fix before the human approves | AWS Security Agent (may now be named AWS Continuum, verify) |
| Tools and identity | Governed per-customer actions | AgentCore Gateway and Identity |

Strands patterns:

| Pattern | Use |
|---|---|
| Agents as Tools | Supervisor calls Triage, Investigator, Remediator, Reporter |
| Graph | Fixed incident workflow with approval gates |
| Swarm | Optional: parallel investigators on a hard incident |
| Session manager with AgentCore Memory | Short-term context per incident, long-term incident memory |

Special prizes this targets: AgentCore, Strands, Frontier Agents, Bedrock, Quick.

## Safety design

| Control | How |
|---|---|
| Read and write separation | Investigation uses a read-only role. Fixes use a different role limited to 3 actions. |
| Allow-list of actions | Remediator can only pick restart, scale out or roll back. Anything else escalates. |
| Human approval | No write action runs without an explicit approve in the console. |
| Audit trail | Every decision, tool call and approval stored with timestamp and actor. |
| Tenant isolation | Each incident carries a customer ID. Tools assume only that customer's role. |
| Verification | Agent checks the alarm cleared, and escalates if not. |

## Build plan (phases, in order)

| Phase | Goal | Work | Done when |
|---|---|---|---|
| 0. Pre-flight | Know what you can use | Check Rules and eligibility (MSP or APN). Request the $200 credits. Create the private repo and share with `testing@devpost.com` and `aws-msp@amazon.com`. Confirm Bedrock model access, AgentCore, and whether DevOps Agent, Kiro and Security Agent are available and callable | Written list of what is available |
| 1. Target environment | Something to break and fix | Sample app in 2 customer stacks. 3 fault injectors, CloudWatch alarms, cross-account roles | Each fault reliably triggers its alarm |
| 2. Event pipeline | Alerts reach control plane | Central bus, ingest Lambda, incident and audit tables | A fault creates an incident record |
| 3. Core agents | Loop works without extras | Strands Triage, Investigator, Remediator with CloudWatch and fix tools. Deploy to AgentCore Runtime | Alert in, root cause and proposed fix out |
| 4. Control and safety | Production-grade | Graph workflow, approval gate, read/write roles, audit log, verify step | Fix runs only after approval, audit log shows it |
| 5. Memory and multi-tenant | Differentiators | AgentCore Memory read and write, customer switching via Gateway and Identity | Repeat incident recognised from memory, both customers work |
| 6. Frontier Agents | Extra prize | DevOps Agent as investigation tool. Then Kiro fix PR. Then Security Agent review | At least DevOps Agent works end to end |
| 7. UI and reporting | Something to show | Ops console, customer report page or Quick dashboard, public URL | Logged-out browser opens the public URL |
| 8. Measurement | Real impact numbers | Time each fault manually, then with the agent, several runs each | Table of MTTR before and after |
| 9. Submission pack | All required items | Architecture diagram, HLD doc, README with run instructions, 3-minute video on public YouTube, written description, track and service selection | Everything submitted, with buffer before deadline |

## Cut order if short on time

| Cut first | Then | Never cut |
|---|---|---|
| Security Agent and Kiro | Quick dashboard (use a plain page) | Deployed public URL |
| Swarm pattern | Third fault type | Approval gate and audit log |
| Slack approval (use web button) | Second customer account (use two stacks in one account) | Measured MTTR numbers |
| | | HLD doc, diagram, repo access, demo video |

## Submission checklist

- [ ] Track selected: Track 1
- [ ] AWS AI services listed
- [ ] Text description: features, problem, measurable outcomes
- [ ] Deployed public URL (tested logged out)
- [ ] Private repo shared with `testing@devpost.com` and `aws-msp@amazon.com`, showing AWS AI services in code, with run instructions
- [ ] Demo video, about 3 minutes, public on YouTube
- [ ] Architecture diagram
- [ ] HLD doc

## 3-minute demo outline

| Time | Show |
|---|---|
| 0:00 to 0:25 | The MSP problem and the manual baseline |
| 0:25 to 1:45 | Live fault, agents triage, investigate, propose a fix, memory hit from a past incident |
| 1:45 to 2:15 | Human approves, fix runs, service recovers |
| 2:15 to 2:45 | Switch customer account, show the customer outcomes report |
| 2:45 to 3:00 | MTTR before and after, architecture slide, AWS services used |

## HLD doc outline

| Section | Content |
|---|---|
| Problem and users | MSP incident handling pain, who uses the system |
| Architecture | Diagram above with a short note per component |
| Agent design | Roles, graph, tools, memory |
| Security and tenancy | Roles, isolation, approval, audit |
| Scalability | Onboarding a new customer account (deploy a role and an alarm rule) |
| Observability and operations | Tracing, logs, failure handling |
| Results | MTTR table and what the demo shows |
| Limitations and next steps | Honest list |

## Open risks

| Risk | Action |
|---|---|
| MSP or APN eligibility unconfirmed | Check the Rules tab first |
| Frontier Agents were in preview at launch, availability and API access unverified | Settle in phase 0. The rest of the plan does not depend on it |
| Package names and CLI commands differ across tutorials | Follow current official AWS docs |
| Overlap with the Cardano DevX hackathon (due 13 Dec 18:00 UTC) | Doing both is unrealistic |
