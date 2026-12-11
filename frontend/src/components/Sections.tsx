import { BUILT, FAQ, SERVICES, STATUS, STEPS } from "@/lib/content";
import { Icon } from "@/components/Icon";
import { Brand } from "@/components/Logo";

const Head = ({ kicker, title, sub }: { kicker: string; title: string; sub?: string }) => (
  <div className="head"><p className="kicker">{kicker}</p><h2>{title}</h2>{sub && <p className="sub">{sub}</p>}</div>
);

export function Sections() {
  return (
    <>
      <section className="s" id="how">
        <Head kicker="How it works" title="From alarm to verified fix" />
        <div className="steps">{STEPS.map(([t, b], n) => <div className="step" key={t}><div className="n">{n + 1}</div><h4>{t}</h4><p>{b}</p></div>)}</div>
        <div className="arch"><Architecture /></div>
      </section>

      <section className="s" id="features">
        <Head kicker="Features" title="What Nocturne does" />
        <div className="grid3">
          {BUILT.map(([ic, t, b]) => <div className="feat" key={t}><div className="iconbox"><Icon name={ic} /></div><h4>{t}</h4><p>{b}</p></div>)}
        </div>
      </section>

      <section className="s" id="services">
        <Head kicker="AWS services" title="Where each service is used" sub="Written in code is not the same as deployed. The status column says which is which." />
        <div className="card"><div className="tablewrap"><table className="svc"><tbody>
          {SERVICES.map((s) => <tr key={s.name}><td>{s.name}</td><td>{s.use}</td><td><span className={`chip ${s.tone}`}>{s.status}</span></td></tr>)}
        </tbody></table></div></div>
        <div className="card" style={{ marginTop: 20 }}><h3>Project status</h3>
          {STATUS.map((s) => <div className="statusrow" key={s.label}><span>{s.label}</span><span className={`chip ${s.tone}`}>{s.value}</span></div>)}
        </div>
      </section>

      <section className="s" id="faq">
        <Head kicker="FAQ" title="Questions" />
        {FAQ.map(([q, a], n) => <details key={q} open={n === 0}><summary>{q}</summary><p>{a}</p></details>)}
      </section>
    </>
  );
}

const FOOT: [string, [string, string][]][] = [
  ["Product", [["Dashboard", "/app"], ["How it works", "#how"], ["Features", "#features"]]],
  ["Platform", [["AWS services", "#services"], ["Safety questions", "#faq"], ["Simulator", "/app/simulator"]]],
  ["Operate", [["Approvals", "/app/approvals"], ["Reports", "/app/reports"], ["Settings", "/app/settings"]]],
];

export function Footer() {
  return (
    <footer className="site"><div className="wrap">
      <div className="cols">
        <div className="about">
          <div className="brand"><Brand /></div>
          <p>Incident response for managed service providers. Agents investigate and propose, a named person approves, and every step is recorded.</p>
        </div>
        {FOOT.map(([title, links]) => (
          <nav key={title} aria-label={title}>
            <h4>{title}</h4>
            {links.map(([label, href]) => <a key={label} href={href}>{label}</a>)}
          </nav>
        ))}
      </div>
      <div className="legal">
        <span>© 2026 Nocturne</span>
        <span>A working prototype, tested offline and not yet deployed. Not affiliated with or endorsed by Amazon or AWS.</span>
      </div>
    </div></footer>
  );
}

function Box({ x, y, w, h, title, sub, fill, ink, stroke = "#E6E9F0" }: { x: number; y: number; w: number; h: number; title: string; sub: string; fill: string; ink: string; stroke?: string }) {
  return (
    <>
      <rect x={x} y={y} width={w} height={h} rx={10} fill={fill} stroke={stroke} />
      <text x={x + w / 2} y={y + h / 2 - 2} textAnchor="middle" fontWeight={600} fontSize={13} fill={ink}>{title}</text>
      <text x={x + w / 2} y={y + h / 2 + 15} textAnchor="middle" fontSize={11} fill={ink} opacity={0.7}>{sub}</text>
    </>
  );
}
const Arrow = ({ x1, y, x2 }: { x1: number; y: number; x2: number }) => (
  <><path d={`M${x1} ${y}H${x2 - 6}`} stroke="#9AA0B4" strokeWidth={1.6} /><path d={`m${x2 - 9} ${y - 4} 6 4-6 4`} fill="none" stroke="#9AA0B4" strokeWidth={1.6} /></>
);

function Architecture() {
  return (
    <svg viewBox="0 0 790 196" aria-label="Architecture: customer account, alarm forwarder, control plane, human approval, fix and verify">
      <Box x={10} y={42} w={150} h={84} title="Customer account" sub="ECS service, alarms" fill="#fff" ink="#0F1222" /><Arrow x1={160} y={84} x2={200} />
      <Box x={200} y={42} w={130} h={84} title="Alarm forwarder" sub="EventBridge + Lambda" fill="#fff" ink="#0F1222" /><Arrow x1={330} y={84} x2={368} />
      <rect x={368} y={8} width={256} height={152} rx={14} fill="#F2F4FF" stroke="#CBD3FF" />
      <text x={496} y={28} textAnchor="middle" fontWeight={700} fontSize={12} fill="#0000FF">NOCTURNE CONTROL PLANE</text>
      <Box x={382} y={40} w={108} h={50} title="Triage" sub="Bedrock" fill="#0000FF" ink="#fff" stroke="#0000FF" />
      <Box x={502} y={40} w={108} h={50} title="Investigate" sub="read-only tools" fill="#0000FF" ink="#fff" stroke="#0000FF" />
      <Box x={382} y={100} w={108} h={50} title="Propose" sub="allow-listed" fill="#0000FF" ink="#fff" stroke="#0000FF" />
      <Box x={502} y={100} w={108} h={50} title="Report" sub="audit trail" fill="#0000FF" ink="#fff" stroke="#0000FF" />
      <Arrow x1={624} y={84} x2={664} />
      <Box x={664} y={22} w={116} h={60} title="Human approval" sub="a named person" fill="#FFF4E0" ink="#B54708" stroke="#F6DDB0" />
      <Box x={664} y={94} w={116} h={60} title="Fix and verify" sub="scoped write role" fill="#fff" ink="#0F1222" />
      <text x={10} y={184} fontSize={11} fill="#6B7084">Memory (AgentCore) informs triage. A failed fix or failed verification escalates to an engineer.</text>
    </svg>
  );
}
