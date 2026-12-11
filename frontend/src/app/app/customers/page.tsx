"use client";

import Link from "next/link";
import { CustomerCards } from "@/components/Dashboard";
import { useNoc } from "@/components/app/NocContext";

export default function Customers() {
  const d = useNoc();
  return (
    <>
      <p className="sub">Each customer has its own read-only and write roles. Select one to filter the dashboard.</p>
      <CustomerCards customers={d.customers} selected={d.customer} onPick={(id) => d.pickCustomer(id === d.customer ? "" : id)} />
      {d.customer && <Link className="callout" href="/app/reports">Open the outcomes report →</Link>}
    </>
  );
}
