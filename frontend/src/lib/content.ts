// Static page content written by us (not from the API). Keep the claims here true: "in code" is not "deployed".

export const TRACKS = [
  { main: true, tag: "Our track", title: "Track 1: Run Your MSP Better",
    body: "AI improves internal MSP operations with measurable efficiency gains. Nocturne takes over the slow part of incident response: finding the customer and resource, reading logs and metrics, recalling past fixes, and proposing the safe next step.",
    points: ["Incident response and alert handling, end to end", "Measured: mean time to resolve, agent time, approval wait, automation rate", "Time saved is compared against manually timed baselines", "Works across many customer AWS accounts from one control plane"] },
  { main: false, tag: "Supporting angle", title: "Track 2: Deliver AI-Driven Outcomes for Customers",
    body: "The same data becomes something the MSP can show its own customers. Each customer gets an outcomes report, so the AI NOC reads as a service, not just an internal tool.",
    points: ["Per-customer outcomes report: incidents handled, SLA compliance", "Engineer hours saved and estimated cost avoided", "We submit to one track: Track 1. This is the extension, not a second entry"] },
];

export const BUILT: [string, string, string][] = [
  ["bot", "Four specialist agents", "Triage, Investigator, Remediator and Reporter on Strands Agents with Amazon Bedrock, typed outputs, and a rule-based fallback if the model fails."],
  ["shield", "Safety layer", "Read-only agent tools, a three-action allow-list, blast-radius and confidence checks, one-time human approval, then verify and escalate."],
  ["pulse", "Tracking and analytics", "Every step is an event. MTTD, MTTR, agent time, approval wait, SLA, automation rate and time saved are computed from timestamps."],
  ["db", "Incident memory", "Per-customer memory of past incidents and fixes, with an AgentCore Memory adapter alongside the local store."],
  ["key", "Multi-account access", "Separate read and write roles per customer with an ExternalId, assumed through STS. ECS and CloudWatch target written."],
  ["cloud", "Infrastructure as code", "CDK stacks for a customer sample environment (service, alarms, forwarder) and the control plane. The API key is generated in Secrets Manager."],
  ["wrench", "Operator tooling", "Pre-flight, smoke test, fault injection, agent evaluation, baseline timer, measurement and a submission-table generator that refuses simulated data."],
  ["flask", "Tests and CI", "Automated tests for the backend, the infrastructure and this frontend run offline against an AWS emulator, with a CI workflow."],
  ["audit", "Audit trail and dashboard", "Every decision, tool call, approval and execution is recorded with actor and time, and shown in this dashboard."],
];

export type Deploy = "ok" | "todo";
export const SERVICES: { name: string; use: string; status: string; tone: Deploy }[] = [
  { name: "Amazon Bedrock", use: "Reasoning for the four agents", status: "In code, not deployed", tone: "todo" },
  { name: "Strands Agents", use: "Agent framework with typed outputs and read-only tools", status: "In code, tested offline", tone: "ok" },
  { name: "Bedrock AgentCore Memory", use: "Long-term memory of past incidents per customer", status: "Adapter written, not deployed", tone: "todo" },
  { name: "Bedrock AgentCore Runtime", use: "Hosts the agent workflow (entrypoint tested locally)", status: "Not deployed", tone: "todo" },
  { name: "AWS DevOps Agent", use: "Triggered in parallel through its webhook; its analysis is not consumed", status: "Untested against the real service", tone: "todo" },
];

export const STATUS: { label: string; value: string; tone: Deploy }[] = [
  { label: "Built and tested offline", value: "Done", tone: "ok" },
  { label: "Deployed on AWS with a public URL", value: "Not yet", tone: "todo" },
  { label: "Run against a real Bedrock model", value: "Not yet", tone: "todo" },
  { label: "Measured results on live incidents", value: "Not yet", tone: "todo" },
];

export const STEPS: [string, string][] = [
  ["Alarm arrives", "A CloudWatch alarm in a customer account is forwarded to the control plane, tagged with the customer and resource."],
  ["Triage", "An agent sets severity and category, and recalls similar past incidents for that customer."],
  ["Investigate", "An agent reads metrics, logs and recent deployments with read-only tools and cites its evidence."],
  ["Propose", "One fix from a short allow-list, checked for blast radius and confidence. Rollbacks are never auto-approved."],
  ["Human approves", "A named person approves or rejects. Approval is one-time and atomic, and it is recorded."],
  ["Fix, verify, report", "A narrow write role runs the fix, alarms are polled to confirm recovery, and failure escalates to an engineer."],
];

export const FAQ: [string, string][] = [
  ["Can the agents change my infrastructure on their own?", "No. Agents only have read-only tools. A fix runs only after a named person approves it, using a separate, narrowly scoped write role, and only one of three allowed actions: restart a service, scale it out, or roll back a deployment."],
  ["What if the fix does not work?", "Nocturne polls the customer's alarms after the fix. If they do not clear, or the fix itself errors, it escalates to an engineer instead of retrying. If the model call fails, it falls back to rule-based triage."],
  ["Are the numbers on this page real?", "Only when the badge at the top says live. In simulator mode incidents resolve in about a second, so time saved and cost avoided are not real impact. Real numbers need a deployed system and manually timed baselines."],
  ["What stops a malicious log line from steering the agent?", "Logs and alerts are treated as untrusted. The prompts say so, but the real protection is structural: read-only tools, an action allow-list, a blast-radius check and human approval. This page renders all incident data as plain text."],
];
