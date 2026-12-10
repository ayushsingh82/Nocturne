"use client";

import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useDashboard } from "@/lib/useDashboard";
import type { Incident } from "@/lib/types";
import { ApprovalQueue, CustomerCards, IncidentDetail, IncidentTable, ReportCard, SimPanel, Tiles } from "@/components/Dashboard";
import { Decision, DecisionDialog } from "@/components/DecisionDialog";
import { Header } from "@/components/Header";

/** Owns the live state (customer filter, selected incident, API key). Static sections arrive as props from the server page. */
export function Console({ hero, project, footer }: { hero: ReactNode; project: ReactNode; footer: ReactNode }) {
  const [key, setKey] = useState<string | null>(null);
  const [customer, setCustomer] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [decision, setDecision] = useState<Decision | null>(null);
  const d = useDashboard(key, customer, selected);

  useEffect(() => { setKey(localStorage.getItem("noc_key") ?? ""); }, []);

  const pickCustomer = (id: string) => { setCustomer(id); setSelected(null); };
  const askKey = () => {
    const k = window.prompt("API key (blank to clear):", key ?? "");
    if (k !== null) { setKey(k); localStorage.setItem("noc_key", k); }
  };
  const select = (id: string) => { setSelected(id); setTimeout(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth" }), 250); };

  async function confirm(who: string, reason: string) {
    if (!decision) return;
    await api(`/api/incidents/${encodeURIComponent(decision.id)}/${decision.verb}`, key ?? "", {
      method: "POST", body: JSON.stringify({ approver: who, reason: decision.verb === "reject" ? reason : "" }),
    });
    setDecision(null);
    await d.refresh();
  }
  const ask = (i: Incident, verb: "approve" | "reject") => setDecision({ id: i.id, verb, title: i.title || i.alert.alarm_name });

  async function fire(fault: string) {
    const target = customer || d.customers[0]?.id;
    if (!target) return;
    await api("/api/sim/faults", key ?? "", { method: "POST", body: JSON.stringify({ customer_id: target, resource_id: `${fault}-${Date.now() % 100000}`, fault }) });
    await d.refresh();
  }

  return (
    <>
      <Header customers={d.customers} customer={customer} onCustomer={pickCustomer} source={d.summary?.data_source ?? null} onKey={askKey} />
      <main id="top">
        {hero}
        <div className="wrap">
          <div id="banner">
            {d.summary?.data_source === "simulated" && (
              <div className="banner">SIMULATED DATA: incidents resolve in about a second, so time saved and cost avoided are NOT real impact. Use a live deployment and measured baselines for real numbers.</div>
            )}
            {d.error && <div className="banner">{d.error}</div>}
          </div>

          <section className="s" id="overview">
            <div className="head"><p className="kicker">Overview</p><h2>How the NOC is doing</h2><p className="sub">Computed from recorded incident timestamps. Check the data source badge before quoting any number.</p></div>
            <Tiles s={d.summary} />
          </section>

          <section className="s" id="approvals">
            <div className="head"><p className="kicker">Human in the loop</p><h2>Awaiting your approval</h2><p className="sub">Agents propose. Nothing runs until a named person approves, and every decision is recorded with who and when.</p></div>
            <ApprovalQueue items={d.pending} onDecide={ask} onDetails={select} />
            <SimPanel faults={d.simFaults} onFire={fire} />
          </section>

          <section className="s" id="incidents">
            <div className="head"><p className="kicker">History</p><h2>Incidents</h2></div>
            <div className="card"><div className="tablewrap"><IncidentTable items={d.incidents} onSelect={select} /></div></div>
            {d.detail && <IncidentDetail d={d.detail} />}
          </section>

          <section className="s" id="customers">
            <div className="head"><p className="kicker">Per customer</p><h2>Customers</h2><p className="sub">Each customer has its own read-only and write roles. Select one to filter the whole page and see their outcomes report.</p></div>
            <CustomerCards customers={d.customers} selected={customer} onPick={(id) => pickCustomer(id === customer ? "" : id)} />
            {d.report && <ReportCard r={d.report} />}
          </section>

          {project}
        </div>
      </main>
      {footer}
      <DecisionDialog decision={decision} onClose={() => setDecision(null)} onConfirm={confirm} />
    </>
  );
}
