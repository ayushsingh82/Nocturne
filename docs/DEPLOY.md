# Deploy runbook

**Nothing here has been run against real AWS.** Expect to fix small things. Use a sandbox account.

## 0. Prerequisites

Run `python scripts/preflight.py` (backend venv) first: it reports which of these is missing and how to fix it.

| Need | Check |
|---|---|
| AWS CLI and credentials | `aws sts get-caller-identity` |
| Bedrock model access | enable a Claude model in the Bedrock console for your region; set `model_id` to its ID or inference profile |
| Docker daemon | CDK builds the two container images at deploy time |
| Node and Python 3.12 | CDK CLI via `npx aws-cdk@2`, `uv` for Python |
| CDK bootstrap | `npx aws-cdk@2 bootstrap` (once per account and region) |

## 1. (Optional) AgentCore Memory

```bash
cd backend && .venv/bin/python ../scripts/create_agentcore_memory.py     # prints the memory id
```

## 2. Deploy everything (single account demo)

Shortcut for steps 2 to 4b (pre-flight, deploy, register, smoke test; stops at the first failure; untested on AWS):
`MODEL_ID=<id> scripts/deploy.sh`. The manual steps follow.

```bash
cd infra && uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
npx aws-cdk@2 deploy --all --require-approval never \
  -c model_id=<bedrock-model-or-profile-id> \
  -c external_id_acme-retail=<random> -c external_id_globex-fintech=<random> \
  -c memory_id=<id-from-step-1-or-omit>
```

Outputs: `NocFrontend.FrontendUrl`, `NocMsp.ApiUrl`, `NocMsp.ApiKeySecretArn`, and per customer `AppUrl`, `ReadRoleArn`, `WriteRoleArn`, `ExternalId`.

**API key:** by default CloudFormation generates it in Secrets Manager and ECS injects it into the API task, so it never appears in the template, the CDK context or the task definition. Read it with
`aws secretsmanager get-secret-value --secret-id <ApiKeySecretArn> --query SecretString --output text`.
The alarm forwarder reads the same secret at runtime (same account only). To supply your own key instead, add `-c api_key=<secret>`; that path puts it in plaintext in the stack, so use it only for a throwaway demo or a customer in another account.

### The Next.js frontend (stack `NocFrontend`)

`cdk deploy --all` also deploys `frontend/` on Fargate behind its own ALB. Skip it with `-c frontend=false` (the API still serves
a smaller console at `<ApiUrl>/ui/`). The frontend server proxies `/api/*` to the API, so the browser never calls the API directly.

| Choice | Default | Why |
|---|---|---|
| API key | **Not given to the frontend server.** Each user pastes it into the page ("API key" button) | If the server held it, anyone who can open the frontend URL could approve and reject fixes |
| `-c frontend_inject_key=true` | off | Puts the key (from Secrets Manager) on the server so no one has to paste it. **Anyone with the URL can then approve fixes.** Demo against a sandbox only |
| Image platform | `linux/amd64`, pinned in CDK | Fargate defaults to x86_64. Building on Apple Silicon would otherwise ship arm64 images that crash with "exec format error" |

Both the API and the frontend images are built by CDK, so Docker must be running. Untested on AWS.

## 3. Register customers with their roles

One command registers every deployed customer, reading roles and ExternalIds from the stack outputs and the API key from Secrets Manager
(`--dry-run` prints what it would send):

```bash
python scripts/register_from_stacks.py --region us-east-1
```

Manual form, for a customer in another account:

```bash
python scripts/register_customer.py --api <ApiUrl> --key <api-key> --id acme-retail --name "Acme Retail" \
  --read-role <ReadRoleArn> --write-role <WriteRoleArn> --external-id <ExternalId>
```

## 4. Verify the chain

| Check | How |
|---|---|
| API up | `curl <ApiUrl>/healthz` shows `agent_mode: bedrock`, `data_source: live` |
| Sample app up | `curl <AppUrl>/health` |
| Alarms exist | console: three alarms `noc-<cid>-orders-*` |
| Real model works | fire a fault and read the incident; look for `error` events saying "bedrock call failed" (means it fell back to rules) |

## 4b. Smoke test (proves roles and model work, changes nothing)

```bash
python scripts/smoke_aws.py --api <ApiUrl> --key <api-key> --customer acme-retail --resource acme-retail/acme-retail-orders --check-model
```

It sends a synthetic alert through the deployed system, checks the read-only role returned real data and no
errors were recorded, then **rejects** the proposal so nothing executes. A "bedrock error" failure means the model
id is wrong or not enabled. To score the agents' reasoning on 6 scenarios (2 misleading):
`NOC_AGENT_MODE=bedrock python scripts/eval_agents.py --mode bedrock`.

## AgentCore Runtime (optional, no local Docker)

`backend/agentcore_app.py` is the AgentCore Runtime entrypoint (tested locally through `/ping` and `/invocations`).
The starter toolkit CLI's own help (checked, not run against AWS) says its default `deploy` builds in the cloud
(direct code deploy or CodeBuild) and needs no local Docker:

```bash
pip install bedrock-agentcore-starter-toolkit        # prints that this CLI is deprecated, see below
cd backend
agentcore configure --entrypoint agentcore_app.py --name noc_agent --requirements-file requirements-agentcore.txt
agentcore deploy                                     # default = cloud runtime; --local and --local-build need Docker
agentcore invoke '{"action":"ingest","alert":{...}}'
```

The toolkit CLI says it is **no longer supported** and recommends the new `@aws/agentcore` CLI
(`npm install -g @aws/agentcore`); I have not checked that CLI's syntax, so confirm against its `--help`. Set
`NOC_TARGET=aws` and the other `NOC_*` variables on the runtime. State persists only if you set `NOC_STORE=dynamodb`.
Untested on AWS. Only claim the AgentCore Runtime prize if this is actually deployed and used.

## HTTPS (optional)

Add `-c certificate_arn=<ACM arn> -c domain_name=<name on the certificate>` to the deploy and point that name at the
ALB. Without `domain_name` the forwarders would call the ALB DNS name and fail TLS verification (the stack warns).

## 5. Run the demo faults

```bash
python scripts/inject.py leak --url <AppUrl>                                  # cured by restart
python scripts/inject.py spike --url <AppUrl> --seconds 900                   # cured by scale out
python scripts/inject.py bad_deploy --cluster acme-retail --service acme-retail-orders --url <AppUrl>
python scripts/measure.py --api <ApiUrl> --key <api-key> --live --minutes 15   # approves and tabulates
python scripts/baseline_timer.py --api <ApiUrl> --key <api-key> --customer acme-retail --fault memory_leak   # time a MANUAL fix
python scripts/submission_table.py --api <ApiUrl> --key <api-key>              # Devpost results table; refuses simulated or estimated data
```

## Known risks

| Risk | Detail |
|---|---|
| Bedrock model id | The default is a placeholder; a wrong or disabled id makes every agent fall back to rules |
| Alarm latency | Alarms need about 1 to 3 minutes to fire and clear; tune `NOC_VERIFY_TIMEOUT_S` |
| Leak across tasks | The ECS memory alarm uses the service average; `inject.py leak` posts to many tasks to hit all of them |
| One API task | State is in DynamoDB, but approval claims use an in-process lock: keep the API at 1 task |
| Dashboard | Open `<ApiUrl>/` (served by the API); click "API key" and paste the value from Secrets Manager (see step 2) |
| DevOps Agent (optional) | Create a generic webhook in an Agent Space, then set `NOC_DEVOPS_AGENT_WEBHOOK_URL`, `NOC_DEVOPS_AGENT_SECRET`, `NOC_DEVOPS_AGENT_AUTH` (hmac or bearer) on the API task. Untested against the real service |
| Cost | One ALB and two Fargate tasks per customer stack, plus an ALB and a task for the MSP stack; destroy with `cdk destroy --all` after the demo |
