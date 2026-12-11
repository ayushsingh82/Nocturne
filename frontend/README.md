# Nocturne frontend (Next.js)

The product UI for the AI NOC Agent: landing page, live dashboard, approval queue, incident detail, customer
outcomes report, and an honest project-status section. Next.js 16, React 19, TypeScript (strict). No UI library.

```bash
cd frontend
cp .env.example .env.local        # set NOC_API_URL (and optionally NOC_API_KEY)
npm install
npm run dev                       # http://localhost:3000   (the Python API must be running; or use ../scripts/dev.sh for both)
npm test                          # 9 tests: proxy, formatting, no raw-HTML APIs
../scripts/e2e_local.sh           # full stack + real headless Chrome, 13 checks
npm run typecheck && npm run build
```

Run the API alongside it: `cd backend && uvicorn noc.api.app:app --port 8000` (simulator mode needs no AWS).

## How it talks to the API

The browser only talks to this app. `src/app/api/[...path]/route.ts` forwards `/api/*` to `NOC_API_URL`:

| Property | Why it matters |
|---|---|
| Same-origin | No CORS setup, and an HTTPS frontend can sit in front of an HTTP ALB (the browser never calls the ALB) |
| Optional server-side key | Set `NOC_API_KEY` and the browser never sees the key. Leave it empty and each user pastes the key into the page |
| Path allow-list | Segments must match `[A-Za-z0-9_.:-]` and not be `.` or `..` (tested) |
| 502 on failure | An unreachable API shows a clear error instead of a crash |

## Safety rules for this code

Incident data contains text from customer systems (log lines, alarm names). Everything is rendered as a React text
child, which escapes it. `tests/no-html-injection.test.mjs` fails the build if any file in `src/` uses
`dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval(` or `new Function(`.

## Status (checked, and not checked)

| Checked | How |
|---|---|
| Type check, production build, 9 unit tests | `npm run typecheck`, `npm run build`, `npm test` |
| Live data, approve flow, audit trail | Real headless Chrome driven over the DevTools protocol against the Python API (simulator): empty name refused, typed name recorded as `human:<name>`, markup in an alarm name shown as literal text |
| Not checked | Safari and Firefox, a phone-sized real device, accessibility audit, any deployment |

## Deploying (untested on AWS)

The app needs a Node server (the proxy is a route handler), so it is not a static export. `infra/stacks/frontend.py` deploys it on
ECS Fargate behind an ALB using `frontend/Dockerfile` (standalone output, `linux/amd64`). The standalone server was run locally the
way the container runs it, but the image itself was never built (no Docker in these checks). Amplify Hosting is an untried alternative.

By default the API key is **not** given to the frontend server: each user pastes it. `-c frontend_inject_key=true` injects it from Secrets
Manager, which lets anyone with the URL approve fixes, so use it only for a sandbox demo.

`NOC_API_URL` must be reachable from wherever the Next.js server runs, not from the browser.

The Python API still serves a smaller built-in console at `/ui/` with no Node needed. Use it as the fallback.

## Pages

| Route | What it is |
|---|---|
| `/` | Product landing page |
| `/app` | Dashboard with a sidebar: Overview, Approvals, Incidents, Customers, Reports, Simulator, Settings |
