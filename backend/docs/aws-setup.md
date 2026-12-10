# AWS target setup (per customer account)

`NOC_TARGET=aws` makes the backend use `targets/aws.py`. Each customer account needs the
conventions and two IAM roles below. **None of this has been run against real AWS yet**
(the target is tested against the moto emulator only), so treat the policies as a starting
point and test them in a sandbox account.

## Conventions the target relies on

| Thing | Convention |
|---|---|
| Resource id in alerts | `<ecs-cluster>/<ecs-service>` |
| ECS metrics | `AWS/ECS` CPUUtilization and MemoryUtilization (ClusterName, ServiceName) |
| App metrics | `NOC/App` 5xxErrorRate (Average) and RequestCount (Sum), dimension ServiceName |
| Logs | log group `/ecs/<service>` |
| Alarms | names start with `noc-<service>-` (needed for verification; the target errors without them) |

## Roles (in the customer account)

Both roles trust the MSP account and require an ExternalId (stops another tenant tricking the
MSP into acting on this account: the confused-deputy problem). Set `external_id`,
`read_role_arn`, `write_role_arn`, `region` on the Customer record.

Trust policy (both roles):

```json
{"Version":"2012-10-17","Statement":[{"Effect":"Allow",
  "Principal":{"AWS":"arn:aws:iam::<MSP_ACCOUNT_ID>:role/<NOC_BACKEND_ROLE>"},
  "Action":"sts:AssumeRole",
  "Condition":{"StringEquals":{"sts:ExternalId":"<EXTERNAL_ID>"}}}]}
```

`noc-read` (investigation, never changes anything):

```json
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["cloudwatch:GetMetricData","cloudwatch:DescribeAlarms"],"Resource":"*"},
 {"Effect":"Allow","Action":["logs:FilterLogEvents"],"Resource":"arn:aws:logs:*:*:log-group:/ecs/*:*"},
 {"Effect":"Allow","Action":["ecs:DescribeServices","ecs:ListTaskDefinitions"],"Resource":"*"}]}
```

`noc-write` (only used after a human approves; three actions on ECS services):

```json
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["ecs:UpdateService","ecs:DescribeServices","ecs:ListTaskDefinitions"],"Resource":"*"},
 {"Effect":"Allow","Action":"iam:PassRole","Resource":"<TASK_ROLE_AND_EXECUTION_ROLE_ARNS>",
  "Condition":{"StringEquals":{"iam:PassedToService":"ecs-tasks.amazonaws.com"}}}]}
```

Tighten `ecs:UpdateService` to specific service ARNs per customer in production. `iam:PassRole`
is needed for a rollback or restart because ECS re-registers the task roles.

## Backend settings

| Variable | Default | Meaning |
|---|---|---|
| `NOC_TARGET` | `sim` | `aws` to use the real target |
| `NOC_VERIFY_TIMEOUT_S` | 300 | How long to wait for the alarm to clear after a fix before escalating |
| `NOC_VERIFY_POLL_S` | 15 | Poll interval while verifying |
| `NOC_MAX_TASKS` | 10 | Scale-out ceiling |

With no role ARN set, the target uses the backend's own credentials, which is how a
single-account demo (both "customers" in one account) runs.

## Known limits

| Limit | Detail |
|---|---|
| ECS services only | `resource_type` other than ECS is not supported yet |
| Verification is asynchronous | `POST /approve` returns `202 executing` at once; poll the incident for `resolved` or `escalated` |
| Alarm latency | CloudWatch alarms take minutes to clear, so verification timeouts must be tuned to your alarm periods |
