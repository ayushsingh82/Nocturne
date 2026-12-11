"use client";

import { useEffect, useState } from "react";
import { useNoc } from "@/components/app/NocContext";

export default function Settings() {
  const { apiKey, saveKey, summary } = useNoc();
  const [draft, setDraft] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => { setDraft(apiKey); }, [apiKey]);
  return (
    <>
      <div className="card settings">
        <h3>API key</h3>
        <form className="in" onSubmit={(e) => { e.preventDefault(); saveKey(draft.trim()); setSaved(true); }}>
          <label htmlFor="apikey" className="sr-only">API key</label>
          <input id="apikey" type="password" autoComplete="off" value={draft} onChange={(e) => { setDraft(e.target.value); setSaved(false); }} placeholder="Leave blank for local simulator mode" />
          <button className="btn sm" type="submit">Save</button>
          {saved && <span className="hint">Saved in this browser.</span>}
        </form>
      </div>
      <div className="card settings">
        <h3>Environment</h3>
        <div className="in"><div className="kv"><div>Data source</div><div>{summary?.data_source ?? "..."}</div><div>Allowed fixes</div><div>restart service, scale out, roll back deployment</div></div></div>
      </div>
    </>
  );
}
