import Link from "next/link";
import { FlowArt } from "@/components/FlowArt";

export function Hero() {
  return (
    <section className="hero"><div className="wrap">
      <div className="copy">
        <h1>The <em>night shift</em> your NOC never had.</h1>
        <p className="lead">Agents investigate every alarm and propose one safe fix. You approve it. Nocturne checks it worked.</p>
        <div className="cta"><Link className="btn" href="/app">Open the dashboard</Link><a className="btn ghost" href="#how">See how it works</a></div>
      </div>
      <FlowArt />
    </div></section>
  );
}
