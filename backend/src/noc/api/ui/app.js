// Live dashboard: talks to the API and renders incidents, approvals, customers and reports.
const state = { selected: null, custs: [], key: localStorage.getItem("noc_key") || "" };
const LABEL = { restart_service: "Restart service", scale_out: "Scale out", rollback_deployment: "Roll back deployment", escalate: "Escalate to engineer" };

const fmtS = (s) => s == null ? "-" : s < 90 ? s.toFixed(1) + " s" : (s / 60).toFixed(1) + " min";
const pct = (x) => x == null ? "-" : Math.round(x * 100) + "%";
const when = (iso) => new Date(iso).toLocaleTimeString();

async function api(path, opts = {}) {
  const r = await fetch(path, { ...opts, headers: { "content-type": "application/json", "x-api-key": state.key, ...(opts.headers || {}) } });
  if (!r.ok) throw new Error(r.status + " " + (await r.text()).slice(0, 200));
  return r.json();
}
const q = () => state.cust ? "customer_id=" + encodeURIComponent(state.cust) : "";

function tiles(s) {
  const c = s.counts, items = [
    ["Open incidents", c.open], ["Awaiting approval", c.awaiting_approval, c.awaiting_approval > 0], ["Resolved", c.resolved], ["Escalated", c.escalated + c.rejected],
    ["Mean time to resolve", fmtS(s.mttr_seconds.mean)], ["Agent time", fmtS(s.agent_time_seconds_mean)], ["Approval wait", fmtS(s.approval_wait_seconds_mean)],
    ["Time saved", s.impact.time_saved_hours.toFixed(2) + " h"], ["Est. cost avoided", "$" + Math.round(s.impact.estimated_cost_avoided).toLocaleString()],
    ["Automation rate", pct(s.rates.automation_rate)], ["SLA compliance", pct(s.rates.sla_compliance)], ["Memory-assisted", pct(s.rates.memory_assisted)],
  ];
  $("tiles").replaceChildren(...items.map(([l, v, hot]) => h("div", { class: "tile" + (hot ? " hot" : "") }, h("div", { class: "l" }, l), h("div", { class: "v" }, v))));
  $("src").textContent = s.data_source; $("src").className = "badge " + (s.data_source === "simulated" ? "sim" : "live");
  $("banner").replaceChildren(s.data_source === "simulated"
    ? h("div", { class: "banner" }, "SIMULATED DATA: incidents resolve in about a second, so time saved and cost avoided are NOT real impact. Use a live deployment and measured baselines for real numbers.") : "");
}

async function decide(id, verb) {
  const who = prompt("Your name for the audit trail:", localStorage.getItem("noc_who") || ""); if (!who) return;
  localStorage.setItem("noc_who", who);
  try { await api(`/api/incidents/${id}/${verb}`, { method: "POST", body: JSON.stringify({ approver: who, reason: verb === "reject" ? (prompt("Reason (optional):") || "") : "" }) }); }
  catch (e) { alert(e.message); }
  refresh();
}

function queue(list) {
  if (!list.length) { $("queue").replaceChildren(h("div", { class: "empty" }, icon("check"), "All clear. When an agent proposes a fix it will appear here for approval.")); return; }
  $("queue").replaceChildren(...list.map((i) => {
    const p = i.proposal, sev = i.severity || "unknown", conf = i.confidence == null ? 0 : Math.round(i.confidence * 100);
    return h("div", { class: "prod" },
      h("div", { class: "info" },
        h("div", { class: "iconbox" }, icon(p ? p.action : "server")),
        h("div", {},
          h("h4", {}, i.title || i.alert.alarm_name),
          h("div", { class: "tags" }, h("span", { class: "tag sev-" + sev }, sev), h("span", { class: "tag" }, i.customer_id), h("span", { class: "tag" }, "#" + i.id)),
          h("div", {}, "Root cause: ", i.root_cause || "-", "  ", h("span", { class: "meter", title: "confidence" }, h("i", {}, h("b", { style: `width:${conf}%` })), conf + "% confident")),
          h("ul", {}, (i.evidence || []).map((e) => h("li", {}, e))),
          h("div", { class: "fix" }, h("strong", {}, "Proposed: "), p ? p.action : "-", " on ", p ? p.target_resource : "-", h("span", {}, p ? p.rationale + " Risk: " + p.risk : "")))),
      h("div", { class: "buy" },
        h("div", {}, h("div", { class: "k" }, "Proposed fix"), h("div", { class: "big" }, p ? (LABEL[p.action] || p.action) : "-")),
        h("button", { class: "btn", onclick: () => decide(i.id, "approve") }, "Approve"),
        h("button", { class: "btn danger sm", onclick: () => decide(i.id, "reject") }, "Reject"),
        h("button", { class: "btn ghost sm", onclick: () => select(i.id) }, "Details")));
  }));
}

function incidents(list) {
  $("incidents").replaceChildren(list.length ? h("table", {}, h("thead", {}, h("tr", {}, ["Time", "Incident", "Customer", "Severity", "Cause", "Action", "Status"].map((x) => h("th", {}, x)))),
    h("tbody", {}, list.map((i) => h("tr", { class: "row", onclick: () => select(i.id) },
      h("td", {}, when(i.detected_at)), h("td", {}, i.id), h("td", {}, i.customer_id), h("td", {}, i.severity || "-"),
      h("td", {}, i.root_cause || "-"), h("td", {}, i.proposal ? i.proposal.action : "-"), h("td", { class: "st " + i.status }, i.status))))) : h("div", { class: "empty" }, "No incidents yet."));
}

async function select(id) { state.selected = id; await detail(); $("detail").scrollIntoView({ behavior: "smooth" }); }
async function detail() {
  if (!state.selected) return;
  let d; try { d = await api("/api/incidents/" + state.selected); } catch (e) { return; }
  const i = d.incident, du = d.durations, ev = (x) => h("div", { class: "tl" }, `${when(x.ts)}  ${x.actor}  [${x.kind}]  ${x.summary}${x.duration_ms != null ? " (" + x.duration_ms + " ms)" : ""}`);
  $("detail").hidden = false;
  $("detail").replaceChildren(h("h3", {}, i.id + ": " + (i.title || "")), h("div", { class: "in" },
    h("div", { class: "kv" }, ...[["Status", i.status], ["Root cause", i.root_cause || "-"], ["Fix", i.proposal ? i.proposal.action : "-"], ["Approved by", i.approved_by || "-"],
      ["Result", i.action_result || "-"], ["Verified", String(i.verified)], ["MTTR", fmtS(du.mttr_seconds)], ["Agent time", fmtS(du.agent_time_seconds)],
      ["Approval wait", fmtS(du.approval_wait_seconds)], ["Memory hit", i.memory_hit_id || "-"], ["Summary", i.summary || "-"]].flatMap(([k, v]) => [h("div", {}, k), h("div", {}, v)])),
    h("div", { class: "grid2" }, h("div", {}, h("h5", {}, "Timeline"), d.timeline.map(ev)), h("div", {}, h("h5", {}, "Audit trail (actions and decisions)"), d.audit.map(ev)))));
}

function custCards() {
  $("custcards").replaceChildren(...state.custs.map((c) => h("button", { type: "button", class: "cust" + (state.cust === c.id ? " on" : ""), onclick: () => pick(c.id) },
    h("div", { class: "iconbox" }, icon("building")),
    h("div", {}, h("strong", {}, c.name), h("span", {}, "id " + c.id + (c.tier ? " · " + c.tier : "")), h("span", {}, "SLA " + c.sla_resolution_minutes + " min to resolve")))));
}
function pick(id) { state.cust = state.cust === id ? "" : id; $("cust").value = state.cust; state.selected = null; $("detail").hidden = true; custCards(); refresh(); }

async function report() {
  if (!state.cust) { $("report").hidden = true; return; }
  const r = await api(`/api/customers/${state.cust}/report`), x = r.headline;
  $("report").hidden = false;
  $("report").replaceChildren(h("h3", {}, "Customer outcomes report: " + r.customer.name), h("div", { class: "in" },
    h("div", { class: "kv" }, ...[["Incidents handled", x.incidents_handled], ["Resolved (with approval)", x.resolved_automatically_with_approval], ["Needed an engineer", x.needed_engineer],
      ["SLA compliance", pct(x.sla_compliance)], ["Mean time to resolve", fmtS(x.mean_time_to_resolve_seconds)], ["Engineer hours saved", x.engineer_hours_saved.toFixed(2)],
      ["Est. cost avoided", "$" + Math.round(x.estimated_cost_avoided).toLocaleString()], ["Data source", r.data_source]].flatMap(([k, v]) => [h("div", {}, k), h("div", {}, v)])),
    h("h5", {}, "Incidents in this report"), h("ul", {}, r.incidents.map((i) => h("li", {}, `${when(i.when)} [${i.status}] ${i.summary || ""}`)))));
}

async function sim() {
  try { const faults = await api("/api/sim/faults"); $("sim").hidden = false;
    $("simbtns").replaceChildren(...faults.map((f) => h("button", { class: "btn ghost sm", onclick: async () => {
      const c = state.cust || (state.custs[0] && state.custs[0].id); if (!c) return;
      await api("/api/sim/faults", { method: "POST", body: JSON.stringify({ customer_id: c, resource_id: f + "-" + Date.now() % 100000, fault: f }) }); refresh(); } }, f))); }
  catch (e) { $("sim").hidden = true; }
}

let busy = false;
async function refresh() {
  if (busy) return; busy = true;
  try {
    const [s, pending, all] = await Promise.all([api("/api/metrics/summary?" + q()), api("/api/incidents?status=awaiting_approval&" + q()), api("/api/incidents?limit=50&" + q())]);
    tiles(s); queue(pending); incidents(all); await detail(); await report();
  } catch (e) { $("banner").replaceChildren(h("div", { class: "banner" }, "Cannot reach the API: " + e.message + (String(e.message).startsWith("401") ? " (click API key)" : ""))); }
  busy = false;
}

(async function init() {
  $("keybtn").onclick = () => { const k = prompt("API key (blank to clear):", state.key); if (k !== null) { state.key = k; localStorage.setItem("noc_key", k); refresh(); } };
  $("cust").onchange = (e) => { state.cust = e.target.value; state.selected = null; $("detail").hidden = true; custCards(); refresh(); };
  try { state.custs = await api("/api/customers"); for (const c of state.custs) $("cust").append(h("option", { value: c.id }, c.name)); custCards(); } catch (e) {}
  await sim(); refresh(); setInterval(refresh, 3000);
})();
