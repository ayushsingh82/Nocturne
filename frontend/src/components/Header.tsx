"use client";

import type { Customer } from "@/lib/types";
import { Icon } from "@/components/Icon";

const NAV: [string, string][] = [["overview", "Overview"], ["approvals", "Approvals"], ["incidents", "Incidents"], ["customers", "Customers"], ["project", "Project"], ["how", "How it works"]];

export function Header({ customers, customer, onCustomer, source, onKey }: {
  customers: Customer[]; customer: string; onCustomer: (id: string) => void; source: string | null; onKey: () => void;
}) {
  return (
    <header><div className="wrap">
      <a className="brand" href="#top" aria-label="Nocturne, AI NOC Agent">
        <span className="mark"><Icon name="shield" /></span>
        <span><strong>Nocturne</strong><small>AI NOC Agent</small></span>
      </a>
      <nav aria-label="Sections">{NAV.map(([id, label]) => <a key={id} href={`#${id}`}>{label}</a>)}</nav>
      <div className="ctl">
        <select aria-label="Customer" value={customer} onChange={(e) => onCustomer(e.target.value)}>
          <option value="">All customers</option>
          {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <span className={`badge ${source === "simulated" ? "sim" : source === "live" ? "live" : ""}`}>{source ?? "..."}</span>
        <button className="keybtn" type="button" onClick={onKey}>API key</button>
      </div>
    </div></header>
  );
}
