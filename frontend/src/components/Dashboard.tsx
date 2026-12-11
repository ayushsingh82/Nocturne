"use client";

import { ACTION_LABEL, clock, confidencePct, fmtS, pct, usd } from "@/lib/format";
import type { Customer, Detail, EventRow, Incident, Report, Summary } from "@/lib/types";
import { Icon } from "@/components/Icon";

// Every value below can originate in a customer system (log lines, alarm names). It is only ever
// rendered as a React text child, which escapes it. Do not introduce raw-HTML APIs here (tests/no-html-injection.test.mjs).

export function Tiles({ s }: { s: Summary | null }) {
  if (!s) return <div className="tiles" aria-busy="true" />;
  const c = s.counts;
  const main: [string, string | number, string, boolean?][] = [
    ["Open incidents", c.open, "alert"], ["Awaiting approval", c.awaiting_approval, "shield", c.awaiting_approval > 0],
    ["Resolved", c.resolved, "check"], ["Mean time to resolve", fmtS(s.mttr_seconds.mean), "clock"],
  ];
  const more: [string, string | number][] = [
    ["Escalated", c.escalated + c.rejected], ["Agent time", fmtS(s.agent_time_seconds_mean)], ["Approval wait", fmtS(s.approval_wait_seconds_mean)],
    ["Time saved", `${s.impact.time_saved_hours.toFixed(2)} h`], ["Est. cost avoided", usd(s.impact.estimated_cost_avoided)],
    ["Automation rate", pct(s.rates.automation_rate)], ["SLA compliance", pct(s.rates.sla_compliance)], ["Memory-assisted", pct(s.rates.memory_assisted)],
  ];
  return (
    <>
      <div className="kpis">
        {main.map(([l, v, icon, hot]) => (
          <div key={l} className={`kpi${hot ? " hot" : ""}`}><span className="ki"><Icon name={icon} /></span><div className="v">{v}</div><div className="l">{l}</div></div>
        ))}
      </div>
      <div className="stats">{more.map(([l, v]) => <div key={l}><span>{l}</span><strong>{v}</strong></div>)}</div>
    </>
  );
}

export function ApprovalQueue({ items, onDecide, onDetails }: {
  items: Incident[]; onDecide: (i: Incident, verb: "approve" | "reject") => void; onDetails: (id: string) => void;
}) {
  if (!items.length) return <div className="empty"><Icon name="check" />All clear. When an agent proposes a fix it will appear here for approval.</div>;
  return (
    <div className="queue">
      {items.map((i) => {
        const p = i.proposal, sev = i.severity ?? "unknown", conf = confidencePct(i.confidence);
        return (
          <div className="prod" key={i.id}>
            <div className="info">
              <div className="iconbox"><Icon name={p ? p.action : "server"} /></div>
              <div>
                <h4>{i.title || i.alert.alarm_name}</h4>
                <div className="tags"><span className={`tag sev-${sev}`}>{sev}</span><span className="tag">{i.customer_id}</span><span className="tag">#{i.id}</span></div>
                <div>Root cause: {i.root_cause || "-"}{"  "}
                  <span className="meter" title="confidence"><i><b style={{ width: `${conf}%` }} /></i>{conf}% confident</span>
                </div>
                <ul>{(i.evidence ?? []).map((e, n) => <li key={n}>{e}</li>)}</ul>
                <div className="fix"><strong>Proposed: </strong>{p ? p.action : "-"} on {p ? p.target_resource : "-"}<span>{p ? `${p.rationale} Risk: ${p.risk}` : ""}</span></div>
              </div>
            </div>
            <div className="buy">
              <div><div className="k">Proposed fix</div><div className="big">{p ? (ACTION_LABEL[p.action] ?? p.action) : "-"}</div></div>
              <button className="btn" onClick={() => onDecide(i, "approve")}>Approve</button>
              <button className="btn danger sm" onClick={() => onDecide(i, "reject")}>Reject</button>
              <button className="btn ghost sm" onClick={() => onDetails(i.id)}>Details</button>
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function SimPanel({ faults, onFire }: { faults: string[]; onFire: (fault: string) => void }) {
  if (!faults.length) return null;
  return (
    <div className="card" style={{ marginTop: 20 }}>
      <h3>Demo: inject a fault (simulator only)</h3>
      <div className="in" style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        {faults.map((f) => <button key={f} className="btn ghost sm" onClick={() => onFire(f)}>{f}</button>)}
      </div>
    </div>
  );
}

export function IncidentTable({ items, onSelect }: { items: Incident[]; onSelect: (id: string) => void }) {
  if (!items.length) return <div className="empty">No incidents yet.</div>;
  return (
    <table>
      <thead><tr>{["Time", "Incident", "Customer", "Severity", "Cause", "Action", "Status"].map((x) => <th key={x}>{x}</th>)}</tr></thead>
      <tbody>
        {items.map((i) => (
          <tr key={i.id} className="row" tabIndex={0} onClick={() => onSelect(i.id)} onKeyDown={(e) => { if (e.key === "Enter") onSelect(i.id); }}>
            <td>{clock(i.detected_at)}</td><td>{i.id}</td><td>{i.customer_id}</td><td>{i.severity ?? "-"}</td>
            <td>{i.root_cause || "-"}</td><td>{i.proposal ? i.proposal.action : "-"}</td><td className={`st ${i.status}`}>{i.status}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const ev = (x: EventRow, n: number) => (
  <div className="tl" key={n}>{`${clock(x.ts)}  ${x.actor}  [${x.kind}]  ${x.summary}${x.duration_ms != null ? ` (${x.duration_ms} ms)` : ""}`}</div>
);

export function IncidentDetail({ d }: { d: Detail }) {
  const i = d.incident, du = d.durations;
  const rows: [string, string][] = [
    ["Status", i.status], ["Root cause", i.root_cause || "-"], ["Fix", i.proposal ? i.proposal.action : "-"], ["Approved by", i.approved_by || "-"],
    ["Result", i.action_result || "-"], ["Verified", String(i.verified)], ["MTTR", fmtS(du.mttr_seconds)], ["Agent time", fmtS(du.agent_time_seconds)],
    ["Approval wait", fmtS(du.approval_wait_seconds)], ["Memory hit", i.memory_hit_id || "-"], ["Summary", i.summary || "-"],
  ];
  return (
    <div className="card" id="detail" style={{ marginTop: 20 }}>
      <h3>{`${i.id}: ${i.title ?? ""}`}</h3>
      <div className="in">
        <div className="kv">{rows.flatMap(([k, v]) => [<div key={`${k}-k`}>{k}</div>, <div key={`${k}-v`}>{v}</div>])}</div>
        <div className="grid2">
          <div><h5>Timeline</h5>{d.timeline.map(ev)}</div>
          <div><h5>Audit trail (actions and decisions)</h5>{d.audit.map(ev)}</div>
        </div>
      </div>
    </div>
  );
}

export function CustomerCards({ customers, selected, onPick }: { customers: Customer[]; selected: string; onPick: (id: string) => void }) {
  return (
    <div className="custs">
      {customers.map((c) => (
        <button key={c.id} type="button" className={`cust${selected === c.id ? " on" : ""}`} onClick={() => onPick(c.id)} aria-pressed={selected === c.id}>
          <div className="iconbox"><Icon name="building" /></div>
          <div><strong>{c.name}</strong><span>{`id ${c.id}${c.tier ? ` · ${c.tier}` : ""}`}</span><span>{`SLA ${c.sla_resolution_minutes} min to resolve`}</span></div>
        </button>
      ))}
    </div>
  );
}

export function ReportCard({ r }: { r: Report }) {
  const x = r.headline;
  const rows: [string, string | number][] = [
    ["Incidents handled", x.incidents_handled], ["Resolved (with approval)", x.resolved_automatically_with_approval], ["Needed an engineer", x.needed_engineer],
    ["SLA compliance", pct(x.sla_compliance)], ["Mean time to resolve", fmtS(x.mean_time_to_resolve_seconds)], ["Engineer hours saved", x.engineer_hours_saved.toFixed(2)],
    ["Est. cost avoided", usd(x.estimated_cost_avoided)], ["Data source", r.data_source],
  ];
  return (
    <div className="card" style={{ marginTop: 20 }}>
      <h3>{`Customer outcomes report: ${r.customer.name}`}</h3>
      <div className="in">
        <div className="kv">{rows.flatMap(([k, v]) => [<div key={`${k}-k`}>{k}</div>, <div key={`${k}-v`}>{v}</div>])}</div>
        <h5>Incidents in this report</h5>
        <ul>{r.incidents.map((i, n) => <li key={n}>{`${clock(i.when)} [${i.status}] ${i.summary ?? ""}`}</li>)}</ul>
      </div>
    </div>
  );
}
