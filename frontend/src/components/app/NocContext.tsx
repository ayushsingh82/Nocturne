"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { useDashboard, type DashboardData } from "@/lib/useDashboard";
import type { Incident } from "@/lib/types";
import { Decision, DecisionDialog } from "@/components/DecisionDialog";

type Noc = DashboardData & {
  apiKey: string; saveKey: (k: string) => void;
  customer: string; pickCustomer: (id: string) => void;
  select: (id: string) => void; ask: (i: Incident, verb: "approve" | "reject") => void; fire: (fault: string) => Promise<void>;
};

const Ctx = createContext<Noc | null>(null);
export const useNoc = () => {
  const v = useContext(Ctx);
  if (!v) throw new Error("useNoc must be used inside the /app layout");
  return v;
};

/** Live state shared by every /app page. It lives in the layout, so switching sidebar pages keeps data and filters. */
export function NocProvider({ children }: { children: ReactNode }) {
  const [key, setKey] = useState<string | null>(null);
  const [customer, setCustomer] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [decision, setDecision] = useState<Decision | null>(null);
  const router = useRouter();
  const d = useDashboard(key, customer, selected);

  useEffect(() => { setKey(localStorage.getItem("noc_key") ?? ""); }, []);

  const saveKey = (k: string) => { setKey(k); localStorage.setItem("noc_key", k); };
  const pickCustomer = (id: string) => { setCustomer(id); setSelected(null); };
  const select = (id: string) => {
    setSelected(id);
    router.push("/app/incidents");
    setTimeout(() => document.getElementById("detail")?.scrollIntoView({ behavior: "smooth" }), 400);
  };
  const ask = (i: Incident, verb: "approve" | "reject") => setDecision({ id: i.id, verb, title: i.title || i.alert.alarm_name });

  async function confirm(who: string, reason: string) {
    if (!decision) return;
    await api(`/api/incidents/${encodeURIComponent(decision.id)}/${decision.verb}`, key ?? "", {
      method: "POST", body: JSON.stringify({ approver: who, reason: decision.verb === "reject" ? reason : "" }),
    });
    setDecision(null);
    await d.refresh();
  }

  async function fire(fault: string) {
    const target = customer || d.customers[0]?.id;
    if (!target) return;
    await api("/api/sim/faults", key ?? "", { method: "POST", body: JSON.stringify({ customer_id: target, resource_id: `${fault}-${Date.now() % 100000}`, fault }) });
    await d.refresh();
  }

  return (
    <Ctx.Provider value={{ ...d, apiKey: key ?? "", saveKey, customer, pickCustomer, select, ask, fire }}>
      {children}
      <DecisionDialog decision={decision} onClose={() => setDecision(null)} onConfirm={confirm} />
    </Ctx.Provider>
  );
}
