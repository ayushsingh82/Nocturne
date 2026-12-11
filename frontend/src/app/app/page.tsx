"use client";

import Link from "next/link";
import { IncidentTable, Tiles } from "@/components/Dashboard";
import { useNoc } from "@/components/app/NocContext";

export default function Overview() {
  const d = useNoc();
  return (
    <>
      <p className="sub">Computed from recorded incident timestamps. Check the data source badge before quoting any number.</p>
      <Tiles s={d.summary} />
      {d.pending.length > 0 && (
        <Link className="callout" href="/app/approvals">{d.pending.length} fix{d.pending.length > 1 ? "es" : ""} waiting for approval. Review now →</Link>
      )}
      <h2 className="blockh">Recent incidents</h2>
      <div className="card"><div className="tablewrap"><IncidentTable items={d.incidents.slice(0, 6)} onSelect={d.select} /></div></div>
    </>
  );
}
