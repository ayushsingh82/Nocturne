import { test } from "node:test";
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const ROUTE = resolve("src/app/api/[...path]/route.ts");
let n = 0;
async function load(env) {
  Object.assign(process.env, { NOC_API_URL: "http://noc.test", NOC_API_KEY: "" }, env);
  return import(`${pathToFileURL(ROUTE).href}?v=${n++}`); // fresh module so the env is re-read
}
const req = (url, init = {}) => new Request(`http://app.local${url}`, init);
const ctx = (...path) => ({ params: Promise.resolve({ path }) });

test("rejects path traversal and odd segments without calling upstream", async () => {
  const { GET } = await load({});
  let called = false;
  globalThis.fetch = async () => { called = true; return new Response("{}"); };
  for (const bad of [["..", "secret"], [".", "x"], ["a/b"], ["a b"], ["%2e%2e"]]) {
    const r = await GET(req("/api/x"), ctx(...bad));
    assert.equal(r.status, 400, JSON.stringify(bad));
  }
  assert.equal(called, false);
});

test("forwards method, query and body, and uses the client key when no server key is set", async () => {
  const { POST } = await load({});
  let seen;
  globalThis.fetch = async (url, init) => { seen = { url, init }; return new Response('{"ok":true}', { status: 202, headers: { "content-type": "application/json" } }); };
  const r = await POST(req("/api/incidents/INC-1/approve?x=1", { method: "POST", body: '{"approver":"sam"}', headers: { "x-api-key": "client-key", "content-type": "application/json" } }), ctx("incidents", "INC-1", "approve"));
  assert.equal(r.status, 202);
  assert.equal(seen.url, "http://noc.test/api/incidents/INC-1/approve?x=1");
  assert.equal(seen.init.method, "POST");
  assert.equal(seen.init.body, '{"approver":"sam"}');
  assert.equal(seen.init.headers.get("x-api-key"), "client-key");
});

test("a server-side key wins, so the browser never needs it", async () => {
  const { GET } = await load({ NOC_API_KEY: "server-key" });
  let key;
  globalThis.fetch = async (_u, init) => { key = init.headers.get("x-api-key"); return new Response("[]"); };
  await GET(req("/api/customers", { headers: { "x-api-key": "client-key" } }), ctx("customers"));
  assert.equal(key, "server-key");
});

test("an unreachable API becomes a clear 502, not a crash", async () => {
  const { GET } = await load({});
  globalThis.fetch = async () => { throw new Error("ECONNREFUSED"); };
  const r = await GET(req("/api/customers"), ctx("customers"));
  assert.equal(r.status, 502);
  assert.match((await r.json()).detail, /cannot reach the NOC API/);
});
