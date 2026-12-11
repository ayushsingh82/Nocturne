"use client";

import { IncidentDetail, IncidentTable } from "@/components/Dashboard";
import { useNoc } from "@/components/app/NocContext";

export default function Incidents() {
  const d = useNoc();
  return (
    <>
      <p className="sub">Select a row to see its timeline and audit trail.</p>
      <div className="card"><div className="tablewrap"><IncidentTable items={d.incidents} onSelect={d.select} /></div></div>
      {d.detail && <IncidentDetail d={d.detail} />}
    </>
  );
}
