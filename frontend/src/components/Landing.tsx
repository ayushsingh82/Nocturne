import Link from "next/link";
import { Brand } from "@/components/Logo";
import { Hero } from "@/components/Hero";
import { Footer, Sections } from "@/components/Sections";

const NAV: [string, string][] = [["how", "How it works"], ["features", "Features"], ["services", "AWS services"], ["faq", "FAQ"]];

export function Landing() {
  return (
    <>
      <header><div className="wrap">
        <Link className="brand" href="/" aria-label="Nocturne, AI NOC Agent"><Brand /></Link>
        <nav aria-label="Sections">{NAV.map(([id, label]) => <a key={id} href={`#${id}`}>{label}</a>)}</nav>
        <Link className="btn sm" href="/app">Open app</Link>
      </div></header>
      <main>
        <Hero />
        <div className="wrap"><Sections /></div>
      </main>
      <Footer />
    </>
  );
}
