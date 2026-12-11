/** Nocturne mark, built from squares: a crescent (the night shift) and a signal square (something is watching). Original artwork. */
export function Logo({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true" shapeRendering="crispEdges" style={{ flex: "none" }}>
      <rect width="40" height="40" fill="#0000FF" />
      <path d="M8 8h11v13h13v11H8z" fill="#fff" />
      <rect x="24" y="8" width="8" height="8" fill="#fff" />
    </svg>
  );
}

export function Brand({ sub = "AI NOC Agent" }: { sub?: string }) {
  return (<><Logo /><span><strong>Nocturne</strong><small>{sub}</small></span></>);
}
