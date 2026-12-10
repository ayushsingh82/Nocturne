"""HTTP API: the contract the dashboard (and the demo) uses. Run: uvicorn noc.api.app:app"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from ..analytics import Analytics
from ..config import Settings
from ..models import Alert, Baseline, Customer, Status
from ..seed import seed_customers
from ..store_factory import make_store
from ..targets.base import Target
from ..targets.factory import make_target
from ..targets.simulated import FAULTS, SimulatedTarget
from ..workflow import Workflow


class Decision(BaseModel):
    approver: str
    reason: str = ""


class FaultRequest(BaseModel):
    customer_id: str
    resource_id: str = "orders-service"
    fault: str


def create_app(settings: Settings | None = None, target: Target | None = None) -> FastAPI:
    settings = settings or Settings()
    store = make_store(settings)
    seed_customers(store)
    target = target or make_target(settings, store)
    wf = Workflow(settings, store, target)
    analytics = Analytics(store)

    api_key = os.getenv("NOC_API_KEY")
    # Dashboards MUST show this: simulated runs resolve in ~1s, so their time-saved/cost figures are not real impact.
    data_source = "simulated" if isinstance(target, SimulatedTarget) else "live"

    def auth(request: Request, x_api_key: Annotated[str | None, Header()] = None) -> None:
        if request.url.path == "/healthz":      # load balancer health checks carry no key
            return
        if api_key and x_api_key != api_key:
            raise HTTPException(401, "invalid or missing X-API-Key")

    app = FastAPI(title="AI NOC Agent", version="0.1.0", dependencies=[Depends(auth)])
    app.add_middleware(CORSMiddleware, allow_origins=os.getenv("NOC_CORS", "*").split(","),
                       allow_methods=["*"], allow_headers=["*"])
    app.state.wf, app.state.store = wf, store

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "agent_mode": settings.agent_mode, "data_source": data_source}

    # ---- ingest
    @app.post("/api/alerts", status_code=202)
    def ingest(alert: Alert):
        if store.get_customer(alert.customer_id) is None:
            raise HTTPException(404, f"unknown customer '{alert.customer_id}'")
        inc = wf.submit(alert)
        return {"incident_id": inc.id, "status": inc.status.value}

    # ---- incidents
    @app.get("/api/incidents")
    def incidents(customer_id: str | None = None, status: Status | None = None, limit: int = Query(100, le=500)):
        return [i.model_dump(mode="json") for i in store.list_incidents(customer_id=customer_id, status=status, limit=limit)]

    @app.get("/api/incidents/{incident_id}")
    def incident(incident_id: str):
        d = analytics.incident_detail(incident_id)
        if not d:
            raise HTTPException(404, "incident not found")
        return d

    @app.post("/api/incidents/{incident_id}/approve", status_code=202)
    def approve(incident_id: str, body: Decision):
        """Returns at once with status 'executing'; poll the incident for 'resolved' or 'escalated'."""
        try:
            return wf.approve_async(incident_id, body.approver).model_dump(mode="json")
        except KeyError:
            raise HTTPException(404, "incident not found")
        except ValueError as e:
            raise HTTPException(409, str(e))

    @app.post("/api/incidents/{incident_id}/reject")
    def reject(incident_id: str, body: Decision):
        try:
            return wf.reject(incident_id, body.approver, body.reason).model_dump(mode="json")
        except KeyError:
            raise HTTPException(404, "incident not found")
        except ValueError as e:
            raise HTTPException(409, str(e))

    # ---- live feed (poll with ?after_id=<last id seen>)
    @app.get("/api/events")
    def events(after_id: int = 0, limit: int = Query(200, le=1000)):
        return [e.model_dump(mode="json") for e in store.list_events(after_id=after_id, limit=limit)]

    # ---- dashboard metrics
    @app.get("/api/metrics/summary")
    def metrics_summary(customer_id: str | None = None, hours: float | None = None):
        return {**analytics.summary(customer_id, hours), "data_source": data_source}

    @app.get("/api/metrics/timeseries")
    def metrics_timeseries(customer_id: str | None = None, hours: float = 24, bucket_minutes: int = 60):
        return analytics.timeseries(customer_id, hours, bucket_minutes)

    # ---- customers + customer-facing report
    @app.get("/api/customers")
    def customers():
        return [c.model_dump() for c in store.list_customers()]

    @app.put("/api/customers/{customer_id}")
    def upsert_customer(customer_id: str, c: Customer):
        if c.id != customer_id:
            raise HTTPException(400, "id mismatch")
        store.upsert_customer(c)
        return c

    @app.get("/api/customers/{customer_id}/report")
    def report(customer_id: str, hours: float | None = 24 * 30):
        r = analytics.customer_report(customer_id, hours)
        if not r:
            raise HTTPException(404, "customer not found")
        return {**r, "data_source": data_source}

    # ---- manual baselines (measurement phase: time humans doing it by hand)
    @app.post("/api/baselines")
    def add_baseline(b: Baseline):
        return store.add_baseline(b)

    @app.get("/api/baselines")
    def baselines(customer_id: str | None = None):
        return store.list_baselines(customer_id)

    # ---- simulator (demo + measurement only; absent when a real target is configured)
    if isinstance(target, SimulatedTarget):
        @app.get("/api/sim/faults")
        def sim_faults():
            return sorted(FAULTS)

        @app.post("/api/sim/faults", status_code=202)
        def sim_inject(req: FaultRequest):
            if store.get_customer(req.customer_id) is None:
                raise HTTPException(404, "unknown customer")
            try:
                alert = target.inject(req.customer_id, req.resource_id, req.fault)
            except ValueError as e:
                raise HTTPException(400, str(e))
            inc = wf.submit(alert)
            return {"incident_id": inc.id, "fault": req.fault}

    # Dashboard UI: static, no secrets in it (the page asks for the API key and sends it as a header).
    app.mount("/ui", StaticFiles(directory=Path(__file__).parent / "ui", html=True), name="ui")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/ui/")

    return app


app = create_app()
