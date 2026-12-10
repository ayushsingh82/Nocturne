"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

export interface Decision { id: string; verb: "approve" | "reject"; title: string }

/** Names the human for the audit trail. A native <dialog>: focus trap, Esc to close, no HTML parsing. */
export function DecisionDialog({ decision, onClose, onConfirm }: {
  decision: Decision | null; onClose: () => void; onConfirm: (who: string, reason: string) => Promise<void>;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [who, setWho] = useState("");
  const [reason, setReason] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (decision && !d.open) { setWho(localStorage.getItem("noc_who") ?? ""); setReason(""); setErr(""); setBusy(false); d.showModal(); }
    if (!decision && d.open) d.close();
  }, [decision]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!who.trim()) { setErr("Enter your name so the audit trail shows who decided."); return; }
    localStorage.setItem("noc_who", who.trim());
    setBusy(true); setErr("");
    try { await onConfirm(who.trim(), reason); } catch (x) { setErr(x instanceof Error ? x.message : String(x)); setBusy(false); }
  }

  const approve = decision?.verb === "approve";
  return (
    <dialog ref={ref} onClose={onClose} aria-labelledby="decision-title">
      <form onSubmit={submit}>
        <h3 id="decision-title">{approve ? "Approve this fix?" : "Reject this fix?"}</h3>
        <p>{decision?.title}</p>
        <label>Your name (recorded in the audit trail)
          <input value={who} onChange={(e) => setWho(e.target.value)} autoFocus autoComplete="name" />
        </label>
        {!approve && <label>Reason (optional)<textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2} /></label>}
        {err && <p className="err" role="alert">{err}</p>}
        <div className="row">
          <button type="button" className="btn ghost sm" onClick={onClose}>Cancel</button>
          <button type="submit" className={approve ? "btn sm" : "btn danger sm"} disabled={busy}>{busy ? "Working..." : approve ? "Approve" : "Reject"}</button>
        </div>
      </form>
    </dialog>
  );
}
