# Demo

## Local walkthrough (works today, no AWS)

Start it with `scripts/dev.sh`. Say at the start that the data is **simulated**; the dashboard shows that badge.

| Time | Do | Say |
|---|---|---|
| 0:00 to 0:30 | Open http://localhost:3000 | An MSP engineer loses time investigating alarms across many customer accounts |
| 0:30 to 0:50 | **Open app**, then **Simulator**, choose `bad_deploy` | A customer service just broke |
| 0:50 to 1:40 | **Approvals**: read the root cause, evidence, proposed fix and risk | Agents have read-only tools. They propose and cannot execute |
| 1:40 to 2:10 | **Approve**, type your name | A named person decides, and it is recorded |
| 2:10 to 2:40 | **Incidents**, open the row: verified result, timeline, audit trail | Every step has an actor and a time |
| 2:40 to 3:00 | **Reports**, pick the customer | What the MSP can show its customer |

Run `memory_leak` and `traffic_spike` the same way for a restart and a scale out. To start clean, stop the servers and
delete `/tmp/noc-dev.db`.

---

## Real demo video (needs the AWS deployment; about 3 minutes)

Record against the DEPLOYED system only. Judges check that the demo shows the claimed impact.

## Before recording

| Step | Detail |
|---|---|
| Baselines | Time a person doing each fix by hand 2 or 3 times and record them (`scripts/measure.py --baseline cust:fault:minutes`) |
| Measured runs | Run each fault with the agent at least 3 times; keep the table for the HLD and the video |
| Dry run | Do the whole script once end to end, including approvals, and time it |
| Window | Pre-open: the ops view (or the API JSON in a viewer if the UI is not built), the architecture diagram, the AWS console alarms |

## Rehearse

`python scripts/demo_run.py --api <ApiUrl> --key <key> --customer acme-retail --live` walks one incident through the
beats below and pauses at each so you can narrate (use it without `--live` against the simulator for a dry run only).

## Script

| Time | Say and show |
|---|---|
| 0:00 to 0:25 | **Problem.** MSP engineers spend most of an incident investigating across many customer accounts. Show the manual baseline you measured (real number). |
| 0:25 to 1:05 | **Fault.** Inject the bad deployment (`inject.py bad_deploy`). Show the CloudWatch alarm firing, then the incident appearing in the NOC. |
| 1:05 to 1:50 | **Agents.** Show triage, the investigator citing evidence (5xx rate, the deployment 6 minutes ago, the log line), the memory hit if there is one, and the proposed fix with its risk note. Say clearly: agents cannot execute anything. |
| 1:50 to 2:20 | **Approval and fix.** Approve as a human. Show execute, then verify (alarm clears). Show the audit trail with actor and timestamps. |
| 2:20 to 2:45 | **Second customer and report.** Switch customer, show the customer outcomes report (incidents handled, SLA, time saved). |
| 2:45 to 3:00 | **Impact.** Show the measured table: manual baseline vs agent MTTR, agent time vs approval wait. Show the architecture diagram and name the AWS services used. |

## Rules for honest numbers

| Do | Don't |
|---|---|
| Show `data_source: live` | Show simulator numbers as impact |
| Report MTTR including approval wait and agent time separately | Hide the human wait |
| Show one failure or escalation if you have one | Cut every rough edge; it looks staged |
| Use real, measured baselines | Use the configured 45 minute default |
