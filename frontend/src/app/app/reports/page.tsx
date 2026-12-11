"use client";

import { CustomerCards, ReportCard } from "@/components/Dashboard";
import { useNoc } from "@/components/app/NocContext";

export default function Reports() {
  const d = useNoc();
  return (
    <>
      <p className="sub">What an MSP can show each customer: incidents handled, SLA compliance and engineer time.</p>
      <CustomerCards customers={d.customers} selected={d.customer} onPick={d.pickCustomer} />
      {d.report ? <ReportCard r={d.report} /> : <div className="empty" style={{ marginTop: 20 }}>Select a customer to build their report.</div>}
    </>
  );
}
