// End-to-end check of the whole stack, driven through a real browser over the DevTools protocol.
// Run it via scripts/e2e_local.sh (it starts the API, the frontend and Chrome). Exits non-zero if any check fails.
const APP = process.env.APP_URL ?? "http://127.0.0.1:3000";
const CDP = process.env.CDP_PORT ?? "9333";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = 0;
const check = (name, ok, extra = "") => { console.log(`${ok ? "PASS" : "FAIL"}  ${name}${extra ? "  " + extra : ""}`); if (!ok) failed++; };

const targets = await (await fetch(`http://127.0.0.1:${CDP}/json`)).json();
const ws = new WebSocket(targets.find((t) => t.type === "page").webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const pending = new Map();
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } };
const send = (method, params = {}) => new Promise((res) => { const i = ++id; pending.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails.exception?.description ?? r.result.exceptionDetails));
  return r.result.result.value;
};
const until = async (expr, ms = 15000) => { const end = Date.now() + ms; while (Date.now() < end) { if (await ev(expr).catch(() => false)) return true; await sleep(300); } return false; };
const post = (path, body) => fetch(`${APP}${path}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });

try {
  // arrange: a real incident that needs approval, created through the frontend's own proxy
  const fault = await (await post("/api/sim/faults", { customer_id: "acme-retail", resource_id: "e2e-1", fault: "bad_deploy" })).json();
  check("proxy reaches the API and starts an incident", !!fault.incident_id, fault.incident_id);

  await send("Page.enable"); await send("Page.navigate", { url: `${APP}/` });
  check("landing page shows the product and links to the app", await until(`document.querySelector('h1')?.textContent.includes('night shift') && !!document.querySelector('header a[href="/app"]')`));
  await ev(`document.querySelector('header a[href="/app"]').click()`);
  check("Open app leads to the dashboard with a sidebar", await until(`location.pathname === '/app' && document.querySelectorAll('aside .side a').length === 7`));
  const go = async (path) => { await ev(`document.querySelector('aside .side a[href="${path}"]').click()`); return until(`location.pathname === '${path}'`); };
  await go('/app/approvals');
  check("approval card renders from live data", await until(`!!document.querySelector('.prod .buy .btn')`));
  check("simulated-data banner is shown", await ev(`document.body.textContent.includes('SIMULATED DATA')`));
  check("customers loaded into the picker", await ev(`[...document.querySelectorAll('header select option')].map(o => o.textContent).join(',').includes('Acme Retail')`));

  await ev(`[...document.querySelectorAll('.prod .buy button')].find(b => b.textContent === 'Approve').click()`);
  check("approve opens the named-approver dialog", await until(`document.querySelector('dialog')?.open === true`));
  await ev(`document.querySelector('dialog button[type=submit]').click()`); await sleep(300);
  check("an empty name is refused and the dialog stays open", await ev(`!!document.querySelector('dialog .err') && document.querySelector('dialog').open`));
  await ev(`(() => { const i = document.querySelector('dialog input'); Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,'Priya Shah'); i.dispatchEvent(new Event('input',{bubbles:true})); })()`);
  await ev(`document.querySelector('dialog button[type=submit]').click()`);
  check("dialog closes after approving", await until(`!document.querySelector('dialog').open`));

  // the backend must show the human as the approver and verify recovery
  let inc;
  for (let i = 0; i < 30 && !(inc?.status === "resolved"); i++) { await sleep(500); inc = (await (await fetch(`${APP}/api/incidents/${fault.incident_id}`)).json()).incident; }
  check("backend recorded the typed name as the approver", inc?.approved_by === "human:Priya Shah", inc?.approved_by);
  check("the fix ran and was verified", inc?.status === "resolved" && inc?.verified === true, `${inc?.status} verified=${inc?.verified}`);

  // the detail view shows the audit trail as text
  await go('/app/incidents');
  await until(`[...document.querySelectorAll('tr.row')].some(r => r.textContent.includes(${JSON.stringify(fault.incident_id)}))`);
  await ev(`[...document.querySelectorAll('tr.row')].find(r => r.textContent.includes(${JSON.stringify(fault.incident_id)})).click()`);
  check("detail view shows the human actor in the audit trail", await until(`document.querySelector('#detail')?.textContent.includes('human:Priya Shah')`));

  // customer filter + outcomes report
  await go('/app/reports');
  await ev(`[...document.querySelectorAll('.cust')].find(b => b.textContent.includes('Acme Retail')).click()`);
  check("customer report appears when a customer is selected", await until(`document.body.textContent.includes('Customer outcomes report: Acme Retail')`));

  // untrusted text must stay text
  const evil = await (await post("/api/alerts", { customer_id: "acme-retail", alarm_name: "<img src=x onerror=window.__pwned=1>", resource_id: "c/s", metric: "<b>m</b>", value: 1, threshold: 1 })).json();
  await ev(`(() => { const s = document.querySelector('header select'); Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype,'value').set.call(s,''); s.dispatchEvent(new Event('change',{bubbles:true})); })()`);
  await go('/app/incidents');
  await until(`[...document.querySelectorAll('tr.row')].some(r => r.textContent.includes(${JSON.stringify(evil.incident_id)}))`);
  await ev(`[...document.querySelectorAll('tr.row')].find(r => r.textContent.includes(${JSON.stringify(evil.incident_id)})).click()`);
  await until(`document.querySelector('#detail h3')?.textContent.includes('INC-')`);
  check("markup from a customer system is shown literally", await ev(`document.querySelector('#detail h3').textContent.includes('<img src=x onerror=window.__pwned=1>')`));
  check("no element was created from it and no script ran", await ev(`!document.querySelector('main img') && window.__pwned === undefined`));
} catch (e) {
  check("e2e run completed without an exception", false, String(e).slice(0, 300));
}
ws.close();
console.log(failed ? `\n${failed} check(s) FAILED` : "\nall checks passed");
process.exit(failed ? 1 : 0);
