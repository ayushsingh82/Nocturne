import { Icon } from "@/components/Icon";

export function Hero() {
  return (
    <section className="hero"><div className="wrap">
      <div>
        <span className="pill"><i />AI NOC Agent for managed service providers</span>
        <h1>Incident response that <em>runs itself</em>, with you in control.</h1>
        <p className="lead">Alarms from every customer account land in one place. Agents triage, investigate with read-only tools, recall what worked before, and propose one safe fix. A person approves. Nocturne verifies the result and records every step.</p>
        <div className="cta"><a className="btn" href="#approvals">Open approval queue</a><a className="btn ghost" href="#project">What we built</a></div>
        <div className="facts">
          {[["4", "specialist agents"], ["3", "allowed fixes"], ["0", "write tools for agents"], ["100%", "of steps audited"]].map(([n, l]) => <div key={l}><strong>{n}</strong><span>{l}</span></div>)}
        </div>
      </div>
      <div className="shotcol" aria-hidden="true">
        <div className="shot">
          <div className="bar"><i /><i /><i /><span>Example incident (illustration)</span></div>
          <div className="body">
            <div className="al"><Icon name="alert" />High 5xx error rate: 12.4% (threshold 5%)</div>
            <div className="st"><Icon name="eye" /><div><strong>Investigated</strong><span>Errors began right after deploy v42</span></div></div>
            <div className="st"><Icon name="bot" /><div><strong>Proposed</strong><span>Roll back to v41, confidence 92%</span></div></div>
            <div className="st wait"><Icon name="clock" /><div><strong>Waiting for a human</strong><span>Nothing runs until someone approves</span></div></div>
            <div className="acts"><span className="btn">Approve</span><span className="btn ghost">Reject</span></div>
          </div>
        </div>
        <p className="eg">Illustration of the flow. Live incidents appear below.</p>
      </div>
    </div></section>
  );
}
