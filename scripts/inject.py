#!/usr/bin/env python3
"""Inject REAL faults into a deployed sample app (see sample-app/app.py). Needs AWS credentials for bad_deploy.

  inject.py leak       --url http://<app-alb>                       memory leak on all tasks   (cured by restart)
  inject.py spike      --url http://<app-alb> [--rate 6 --seconds 600]  open-loop CPU load       (cured by scale out)
  inject.py bad_deploy --cluster acme-retail --service acme-retail-orders --url http://<app-alb>   (cured by rollback)
  inject.py clear      --url http://<app-alb>

Untested against real AWS. The spike rate assumes 2 tasks of 0.25 vCPU: 6 req/s x 100ms = 0.6 vCPU-s/s overloads
2 tasks (0.5 vCPU) but fits 4 tasks (1.0 vCPU), so scale-out genuinely cures it. Tune --rate for other sizes.
"""
import argparse
import threading
import time
import urllib.request


def post(url: str) -> None:
    try:
        urllib.request.urlopen(urllib.request.Request(url, method="POST"), timeout=5).read()
    except Exception:
        pass


def load(url: str, path: str, rate: float, seconds: float) -> None:
    """Open-loop traffic: requests are issued on a fixed schedule regardless of how fast the service answers."""
    def hit():
        try:
            urllib.request.urlopen(url.rstrip("/") + path, timeout=10).read()
        except Exception:
            pass
    end, nxt = time.time() + seconds, time.time()
    while time.time() < end:
        threading.Thread(target=hit, daemon=True).start()
        nxt += 1.0 / rate
        time.sleep(max(0, nxt - time.time()))


def register_bad_revision(ecs, cluster: str, service: str) -> str:
    """Register a copy of the current task definition with BAD_RELEASE=1 / APP_VERSION=v2 and deploy it."""
    svc = ecs.describe_services(cluster=cluster, services=[service])["services"][0]
    td = ecs.describe_task_definition(taskDefinition=svc["taskDefinition"])["taskDefinition"]
    containers = []
    for c in td["containerDefinitions"]:
        c = dict(c)
        env = {e["name"]: e["value"] for e in c.get("environment", [])}
        env.update({"BAD_RELEASE": "1", "APP_VERSION": "v2"})
        c["environment"] = [{"name": k, "value": v} for k, v in env.items()]
        containers.append(c)
    keep = ("family", "taskRoleArn", "executionRoleArn", "networkMode", "requiresCompatibilities", "cpu", "memory")
    new = ecs.register_task_definition(containerDefinitions=containers, **{k: td[k] for k in keep if k in td})
    arn = new["taskDefinition"]["taskDefinitionArn"]
    ecs.update_service(cluster=cluster, service=service, taskDefinition=arn)
    return arn


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("fault", choices=["leak", "spike", "bad_deploy", "clear"])
    p.add_argument("--url", default=""); p.add_argument("--cluster", default=""); p.add_argument("--service", default="")
    p.add_argument("--rate", type=float, default=6); p.add_argument("--seconds", type=float, default=600)
    a = p.parse_args()
    if a.fault == "leak":
        for _ in range(30):                      # ALB round-robins: hit every task so the SERVICE average memory rises
            post(a.url.rstrip("/") + "/fault/leak")
        print("leak started on the tasks reached; watch MemoryUtilization")
    elif a.fault == "clear":
        for _ in range(30):
            post(a.url.rstrip("/") + "/fault/clear")
    elif a.fault == "spike":
        print(f"sending {a.rate}/s of 100ms CPU work for {a.seconds:.0f}s"); load(a.url, "/work?ms=100", a.rate, a.seconds)
    else:
        import boto3
        print("deployed", register_bad_revision(boto3.client("ecs"), a.cluster, a.service))
        print("sending steady traffic so the 5xx rate is measurable"); load(a.url, "/orders", 5, a.seconds)
