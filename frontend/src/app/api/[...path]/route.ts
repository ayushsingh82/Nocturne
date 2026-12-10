import type { NextRequest } from "next/server";

// Same-origin proxy to the Python NOC API: no CORS, and the API key can stay on the server.
const BASE = (process.env.NOC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const SERVER_KEY = process.env.NOC_API_KEY ?? "";
const SEGMENT = /^[A-Za-z0-9_.:-]+$/;

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }): Promise<Response> {
  const { path } = await ctx.params;
  if (!path.every((s) => SEGMENT.test(s) && s !== "." && s !== "..")) return Response.json({ detail: "bad path" }, { status: 400 });

  const headers = new Headers({ "content-type": req.headers.get("content-type") ?? "application/json" });
  const key = SERVER_KEY || req.headers.get("x-api-key") || "";
  if (key) headers.set("x-api-key", key);

  try {
    const upstream = await fetch(`${BASE}/api/${path.join("/")}${new URL(req.url).search}`, {
      method: req.method, headers, cache: "no-store",
      body: req.method === "GET" || req.method === "HEAD" ? undefined : await req.text(),
    });
    return new Response(upstream.body, { status: upstream.status, headers: { "content-type": upstream.headers.get("content-type") ?? "application/json" } });
  } catch {
    return Response.json({ detail: `cannot reach the NOC API at ${BASE}` }, { status: 502 });
  }
}

export { proxy as GET, proxy as POST, proxy as PUT, proxy as DELETE };
