"use client";

import Link from "next/link";
import { SimPanel } from "@/components/Dashboard";
import { useNoc } from "@/components/app/NocContext";

export default function Simulator() {
  const d = useNoc();
  return (
    <>
      <p className="sub">Break a simulated service and watch the agents work. Choose a customer in the top bar, or the first one is used.</p>
      {d.simFaults.length ? <SimPanel faults={d.simFaults} onFire={d.fire} /> : <div className="empty">No simulator: this deployment is connected to a real environment.</div>}
      <Link className="callout" href="/app/approvals">Go to the approval queue →</Link>
    </>
  );
}
