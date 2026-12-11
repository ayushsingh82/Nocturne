// Animated picture of the product: an alarm travels to the agents, waits for a person, then the fix runs.
const NODES = [
  { y: 16, title: "Alarm", sub: "5xx errors at 12.4%", solid: false },
  { y: 136, title: "Agents investigate", sub: "read-only tools", solid: false },
  { y: 256, title: "You approve", sub: "nothing runs without you", solid: true },
  { y: 376, title: "Fix and verify", sub: "alarm cleared, recorded", solid: false },
];

export function FlowArt() {
  return (
    <svg className="flow" viewBox="0 0 460 456" role="img" aria-label="An alarm goes to the agents, a person approves, then the fix runs and is verified">
      <path className="wire" d="M60 80V376" stroke="#0000FF" strokeWidth="2" fill="none" />
      {NODES.map((n, i) => (
        <g key={n.title}>
          <rect x="28" y={n.y} width="404" height="64" fill={n.solid ? "#0000FF" : "#fff"} stroke={n.solid ? "#0000FF" : "#E6E9F0"} strokeWidth="1.5" />
          <rect x="44" y={n.y + 16} width="32" height="32" fill={n.solid ? "#fff" : "#F2F4FF"} />
          <text x="60" y={n.y + 38} textAnchor="middle" fontSize="15" fontWeight="700" fill="#0000FF">{i + 1}</text>
          <text x="96" y={n.y + 29} fontSize="17" fontWeight="700" fill={n.solid ? "#fff" : "#0F1222"}>{n.title}</text>
          <text x="96" y={n.y + 49} fontSize="13" fill={n.solid ? "#E3E8FF" : "#6B7084"}>{n.sub}</text>
        </g>
      ))}
      <rect className="packet" x="-8" y="-8" width="16" height="16" fill="#0000FF" stroke="#fff" strokeWidth="2">
        <animateMotion dur="6s" repeatCount="indefinite" calcMode="linear" path="M60 80V376" keyPoints="0;0.19;0.19;0.6;0.6;1" keyTimes="0;0.14;0.3;0.48;0.74;1" />
      </rect>
    </svg>
  );
}
