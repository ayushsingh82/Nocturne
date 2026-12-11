"use client";

import { ApprovalQueue } from "@/components/Dashboard";
import { useNoc } from "@/components/app/NocContext";

export default function Approvals() {
  const d = useNoc();
  return (
    <>
      <p className="sub">Nothing runs until a named person approves, and every decision is recorded with who and when.</p>
      <ApprovalQueue items={d.pending} onDecide={d.ask} onDetails={d.select} />
    </>
  );
}
