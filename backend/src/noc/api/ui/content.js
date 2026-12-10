// Static page content written by us (tracks, build overview, service status, workflow, diagram). Not from the API.
// ---------- static content (written by us, not from the API) ----------
$("logo").replaceChildren(icon("shield")); $("logo2").replaceChildren(icon("shield"));
$("shotbody").replaceChildren(
  h("div", { class: "al" }, icon("alert"), "High 5xx error rate: 12.4% (threshold 5%)"),
  ...[["eye", "Investigated", "Errors began right after deploy v42"], ["bot", "Proposed", "Roll back to v41, confidence 92%"]].map(([ic, t, d]) => h("div", { class: "st" }, icon(ic), h("div", {}, h("strong", {}, t), h("span", {}, d)))),
  h("div", { class: "st wait" }, icon("clock"), h("div", {}, h("strong", {}, "Waiting for a human"), h("span", {}, "Nothing runs until someone approves"))),
  h("div", { class: "acts" }, h("span", { class: "btn" }, "Approve"), h("span", { class: "btn ghost" }, "Reject")));

const TRACKS = [
  { main: true, tag: "Our track", title: "Track 1: Run Your MSP Better", body: "AI improves internal MSP operations with measurable efficiency gains. Nocturne takes over the slow part of incident response: finding the customer and resource, reading logs and metrics, recalling past fixes, and proposing the safe next step.",
    pts: ["Incident response and alert handling, end to end", "Measured: mean time to resolve, agent time, approval wait, automation rate", "Time saved is compared against manually timed baselines", "Works across many customer AWS accounts from one control plane"] },
  { main: false, tag: "Supporting angle", title: "Track 2: Deliver AI-Driven Outcomes for Customers", body: "The same data becomes something the MSP can show its own customers. Each customer gets an outcomes report, so the AI NOC reads as a service, not just an internal tool.",
    pts: ["Per-customer outcomes report: incidents handled, SLA compliance", "Engineer hours saved and estimated cost avoided", "We submit to one track: Track 1. This is the extension, not a second entry"] },
];
$("tracks").replaceChildren(...TRACKS.map((t) => h("div", { class: "track" + (t.main ? " main" : "") }, h("span", { class: "tag2" + (t.main ? "" : " soft") }, t.tag), h("h3", {}, t.title), h("p", {}, t.body),
  h("ul", {}, t.pts.map((p) => h("li", {}, icon("check"), p))))));

const BUILT = [
  ["bot", "Four specialist agents", "Triage, Investigator, Remediator and Reporter on Strands Agents with Amazon Bedrock, typed outputs, and a rule-based fallback if the model fails."],
  ["shield", "Safety layer", "Read-only agent tools, a three-action allow-list, blast-radius and confidence checks, one-time human approval, then verify and escalate."],
  ["pulse", "Tracking and analytics", "Every step is an event. MTTD, MTTR, agent time, approval wait, SLA, automation rate and time saved are computed from timestamps."],
  ["db", "Incident memory", "Per-customer memory of past incidents and fixes, with an AgentCore Memory adapter alongside the local store."],
  ["key", "Multi-account access", "Separate read and write roles per customer with an ExternalId, assumed through STS. ECS and CloudWatch target written."],
  ["cloud", "Infrastructure as code", "CDK stacks for a customer sample environment (service, alarms, forwarder) and the control plane. The API key is generated in Secrets Manager."],
  ["wrench", "Operator tooling", "Pre-flight, smoke test, fault injection, agent evaluation, baseline timer, measurement and a submission-table generator that refuses simulated data."],
  ["flask", "Tests and CI", "96 automated tests (backend and infrastructure) run offline against an AWS emulator, with a CI workflow."],
  ["audit", "Audit trail and dashboard", "Every decision, tool call, approval and execution is recorded with actor and time, and shown in this dashboard."],
];
$("built").replaceChildren(...BUILT.map(([ic, t, b]) => h("div", { class: "feat" }, h("div", { class: "iconbox" }, icon(ic)), h("h4", {}, t), h("p", {}, b))));

const SVC = [
  ["Amazon Bedrock", "Reasoning for the four agents", "In code, not deployed"], ["Strands Agents", "Agent framework with typed outputs and read-only tools", "In code, tested offline"],
  ["Bedrock AgentCore Memory", "Long-term memory of past incidents per customer", "Adapter written, not deployed"], ["Bedrock AgentCore Runtime", "Hosts the agent workflow (entrypoint tested locally)", "Not deployed"],
  ["AWS DevOps Agent", "Triggered in parallel through its webhook; its analysis is not consumed", "Untested against the real service"],
];
$("svc").replaceChildren(h("tbody", {}, SVC.map(([a, b, c]) => h("tr", {}, h("td", {}, a), h("td", {}, b), h("td", {}, h("span", { class: "chip " + (c.includes("offline") ? "ok" : "todo") }, c))))));
const STATUS = [["Built and tested offline", "Done", true], ["Deployed on AWS with a public URL", "Not yet", false], ["Run against a real Bedrock model", "Not yet", false], ["Measured results on live incidents", "Not yet", false]];
$("status").replaceChildren(...STATUS.map(([l, v, ok]) => h("div", { class: "statusrow" }, h("span", {}, l), h("span", { class: "chip " + (ok ? "ok" : "todo") }, v))));

const STEPS = [
  ["Alarm arrives", "A CloudWatch alarm in a customer account is forwarded to the control plane, tagged with the customer and resource."],
  ["Triage", "An agent sets severity and category, and recalls similar past incidents for that customer."],
  ["Investigate", "An agent reads metrics, logs and recent deployments with read-only tools and cites its evidence."],
  ["Propose", "One fix from a short allow-list, checked for blast radius and confidence. Rollbacks are never auto-approved."],
  ["Human approves", "A named person approves or rejects. Approval is one-time and atomic, and it is recorded."],
  ["Fix, verify, report", "A narrow write role runs the fix, alarms are polled to confirm recovery, and failure escalates to an engineer."],
];
$("steps").replaceChildren(...STEPS.map(([t, b], n) => h("div", { class: "step" }, h("div", { class: "n" }, n + 1), h("h4", {}, t), h("p", {}, b))));

const box = (x, y, w, hh, t, sub, fill, ink, stroke) => `<rect x="${x}" y="${y}" width="${w}" height="${hh}" rx="10" fill="${fill}" stroke="${stroke || "#E6E9F0"}"/><text x="${x + w / 2}" y="${y + hh / 2 - 2}" text-anchor="middle" font-weight="600" font-size="13" fill="${ink}">${t}</text><text x="${x + w / 2}" y="${y + hh / 2 + 15}" text-anchor="middle" font-size="11" fill="${ink}" opacity=".7">${sub}</text>`;
const arrow = (x1, y, x2) => `<path d="M${x1} ${y}H${x2 - 6}" stroke="#9AA0B4" stroke-width="1.6"/><path d="m${x2 - 9} ${y - 4} 6 4-6 4" fill="none" stroke="#9AA0B4" stroke-width="1.6"/>`;
$("arch").replaceChildren(parseSvg(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 790 196" aria-hidden="true">` +
  box(10, 42, 150, 84, "Customer account", "ECS service, alarms", "#fff", "#0F1222") + arrow(160, 84, 200) + box(200, 42, 130, 84, "Alarm forwarder", "EventBridge + Lambda", "#fff", "#0F1222") + arrow(330, 84, 368) +
  `<rect x="368" y="8" width="256" height="152" rx="14" fill="#F2F4FF" stroke="#CBD3FF"/><text x="496" y="28" text-anchor="middle" font-weight="700" font-size="12" fill="#0000FF">NOCTURNE CONTROL PLANE</text>` +
  box(382, 40, 108, 50, "Triage", "Bedrock", "#0000FF", "#fff", "#0000FF") + box(502, 40, 108, 50, "Investigate", "read-only tools", "#0000FF", "#fff", "#0000FF") +
  box(382, 100, 108, 50, "Propose", "allow-listed", "#0000FF", "#fff", "#0000FF") + box(502, 100, 108, 50, "Report", "audit trail", "#0000FF", "#fff", "#0000FF") + arrow(624, 84, 664) +
  box(664, 22, 116, 60, "Human approval", "a named person", "#FFF4E0", "#B54708", "#F6DDB0") + box(664, 94, 116, 60, "Fix and verify", "scoped write role", "#fff", "#0F1222") +
  `<text x="10" y="184" font-size="11" fill="#6B7084">Memory (AgentCore) informs triage. A failed fix or failed verification escalates to an engineer.</text></svg>`));

