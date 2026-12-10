export const fmtS = (s: number | null | undefined): string =>
  s == null ? "-" : s < 90 ? `${s.toFixed(1)} s` : `${(s / 60).toFixed(1)} min`;

export const pct = (x: number | null | undefined): string => (x == null ? "-" : `${Math.round(x * 100)}%`);

export const usd = (x: number): string => `$${Math.round(x).toLocaleString("en-US")}`;

export const clock = (iso: string): string => new Date(iso).toLocaleTimeString();

/** Confidence as a whole percent clamped to 0..100, so a bad value can never break the layout. */
export const confidencePct = (c: number | null | undefined): number =>
  c == null || Number.isNaN(c) ? 0 : Math.max(0, Math.min(100, Math.round(c * 100)));

export const ACTION_LABEL: Record<string, string> = {
  restart_service: "Restart service", scale_out: "Scale out", rollback_deployment: "Roll back deployment", escalate: "Escalate to engineer",
};
