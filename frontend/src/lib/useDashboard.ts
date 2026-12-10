"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Customer, Detail, Incident, Report, Summary } from "@/lib/types";

export interface DashboardData {
  summary: Summary | null; pending: Incident[]; incidents: Incident[]; detail: Detail | null; report: Report | null;
  customers: Customer[]; simFaults: string[]; error: string | null; refresh: () => Promise<void>;
}

const POLL_MS = 3000;

/** Polls the NOC API through the same-origin proxy. `key === null` means "not read from storage yet": do nothing. */
export function useDashboard(key: string | null, customer: string, selected: string | null): DashboardData {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [pending, setPending] = useState<Incident[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [simFaults, setSimFaults] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const busy = useRef(false);

  // Customers and simulator faults change rarely: load them once per key.
  useEffect(() => {
    if (key === null) return;
    api<Customer[]>("/api/customers", key).then(setCustomers).catch(() => setCustomers([]));
    api<string[]>("/api/sim/faults", key).then(setSimFaults).catch(() => setSimFaults([])); // 404 when a real target is configured
  }, [key]);

  const refresh = useCallback(async () => {
    if (key === null || busy.current) return;
    busy.current = true;
    const qs = customer ? `customer_id=${encodeURIComponent(customer)}` : "";
    try {
      const [s, p, all] = await Promise.all([
        api<Summary>(`/api/metrics/summary?${qs}`, key),
        api<Incident[]>(`/api/incidents?status=awaiting_approval&${qs}`, key),
        api<Incident[]>(`/api/incidents?limit=50&${qs}`, key),
      ]);
      setSummary(s); setPending(p); setIncidents(all); setError(null);
      setDetail(selected ? await api<Detail>(`/api/incidents/${encodeURIComponent(selected)}`, key).catch(() => null) : null);
      setReport(customer ? await api<Report>(`/api/customers/${encodeURIComponent(customer)}/report`, key).catch(() => null) : null);
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0;
      setError(`Cannot reach the API: ${e instanceof Error ? e.message : String(e)}${status === 401 ? " (click API key)" : ""}`);
    } finally {
      busy.current = false;
    }
  }, [key, customer, selected]);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, POLL_MS);
    return () => clearInterval(t);
  }, [refresh]);

  return { summary, pending, incidents, detail, report, customers, simFaults, error, refresh };
}
