#!/usr/bin/env python3
"""Point a customer in the NOC backend at its CDK-created roles.

  register_customer.py --api http://<alb> --key <api-key> --id acme-retail --name "Acme Retail" \
      --read-role <ReadRoleArn> --write-role <WriteRoleArn> --external-id <id> [--region us-east-1]
"""
import argparse
import json
import urllib.request

p = argparse.ArgumentParser()
p.add_argument("--api", required=True); p.add_argument("--key", default="")
p.add_argument("--id", required=True); p.add_argument("--name", required=True)
p.add_argument("--read-role", default=""); p.add_argument("--write-role", default="")
p.add_argument("--external-id", default=""); p.add_argument("--region", default="us-east-1")
p.add_argument("--sla-minutes", type=float, default=15); p.add_argument("--baseline-minutes", type=float, default=45)
p.add_argument("--cost-per-minute", type=float, default=250)
a = p.parse_args()
body = {"id": a.id, "name": a.name, "read_role_arn": a.read_role, "write_role_arn": a.write_role,
        "external_id": a.external_id, "region": a.region, "sla_resolution_minutes": a.sla_minutes,
        "baseline_mttr_minutes": a.baseline_minutes, "cost_per_downtime_minute": a.cost_per_minute}
req = urllib.request.Request(f"{a.api.rstrip('/')}/api/customers/{a.id}", data=json.dumps(body).encode(), method="PUT",
                             headers={"content-type": "application/json", "x-api-key": a.key})
print(urllib.request.urlopen(req, timeout=15).read().decode())
