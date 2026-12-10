// Mirrors the JSON the Python API returns (backend/src/noc/api/app.py). Every string here can contain
// text from customer systems, so it must only ever be rendered as text (React does this by default).

export type ActionName = "restart_service" | "scale_out" | "rollback_deployment" | "escalate";

export interface Proposal { action: ActionName; target_resource: string; rationale: string; risk: string }

export interface Incident {
  id: string; customer_id: string; title?: string | null; alert: { alarm_name: string };
  severity?: string | null; category?: string | null; root_cause?: string | null; confidence?: number | null;
  evidence?: string[]; proposal?: Proposal | null; status: string; detected_at: string;
  approved_by?: string | null; action_result?: string | null; verified?: boolean | null;
  summary?: string | null; memory_hit_id?: string | null;
}

export interface EventRow { ts: string; actor: string; kind: string; summary: string; duration_ms?: number | null }

export interface Detail {
  incident: Incident;
  durations: { mttr_seconds: number | null; agent_time_seconds: number | null; approval_wait_seconds: number | null };
  timeline: EventRow[]; audit: EventRow[];
}

export interface Summary {
  counts: { total: number; open: number; awaiting_approval: number; resolved: number; escalated: number; rejected: number };
  mttr_seconds: { mean: number | null };
  agent_time_seconds_mean: number | null; approval_wait_seconds_mean: number | null;
  impact: { time_saved_hours: number; estimated_cost_avoided: number };
  rates: { automation_rate: number | null; sla_compliance: number | null; memory_assisted: number | null };
  data_source: "simulated" | "live" | string;
}

export interface Customer { id: string; name: string; tier?: string | null; sla_resolution_minutes: number }

export interface Report {
  customer: { name: string };
  headline: {
    incidents_handled: number; resolved_automatically_with_approval: number; needed_engineer: number;
    sla_compliance: number | null; mean_time_to_resolve_seconds: number | null; engineer_hours_saved: number; estimated_cost_avoided: number;
  };
  incidents: { when: string; status: string; summary?: string | null }[];
  data_source: string;
}
