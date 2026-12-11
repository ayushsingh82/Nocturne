"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { Brand } from "@/components/Logo";
import { Icon } from "@/components/Icon";
import { useNoc } from "@/components/app/NocContext";

const NAV: [string, string, string][] = [
  ["/app", "Overview", "pulse"], ["/app/approvals", "Approvals", "shield"], ["/app/incidents", "Incidents", "alert"],
  ["/app/customers", "Customers", "building"], ["/app/reports", "Reports", "audit"], ["/app/simulator", "Simulator", "flask"], ["/app/settings", "Settings", "key"],
];

export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const { customers, customer, pickCustomer, summary, pending, error } = useNoc();
  const source = summary?.data_source ?? null;
  const title = NAV.find(([href]) => href === path)?.[1] ?? "Overview";
  return (
    <div className="shell">
      <aside>
        <Link className="brand" href="/" aria-label="Nocturne home"><Brand /></Link>
        <nav className="side" aria-label="Dashboard">
          {NAV.map(([href, label, icon]) => (
            <Link key={href} href={href} className={path === href ? "on" : ""} aria-current={path === href ? "page" : undefined}>
              <Icon name={icon} />{label}
              {href === "/app/approvals" && pending.length > 0 && <b>{pending.length}</b>}
            </Link>
          ))}
        </nav>
        <p className="asidenote">Agents propose. A named person approves.</p>
      </aside>
      <div className="main">
        <header className="top">
          <h1>{title}</h1>
          <div className="ctl">
            <select aria-label="Customer" value={customer} onChange={(e) => pickCustomer(e.target.value)}>
              <option value="">All customers</option>
              {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <span className={`badge ${source === "simulated" ? "sim" : source === "live" ? "live" : ""}`}>{source ?? "..."}</span>
          </div>
        </header>
        <main className="content">
          {source === "simulated" && (
            <div className="banner">SIMULATED DATA: incidents resolve in about a second, so time saved and cost avoided are NOT real impact. Use a live deployment and measured baselines for real numbers.</div>
          )}
          {error && <div className="banner">{error}</div>}
          {children}
        </main>
      </div>
    </div>
  );
}
