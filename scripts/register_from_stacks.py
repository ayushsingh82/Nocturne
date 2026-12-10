#!/usr/bin/env python3
"""Register every deployed customer stack with the NOC API, reading the values from CloudFormation outputs.

Replaces copying ApiUrl / roles / ExternalId by hand (DEPLOY.md step 3).

  register_from_stacks.py [--region us-east-1] [--key <api-key>]   # key is read from Secrets Manager if omitted
  register_from_stacks.py --dry-run                                  # print what would be registered
"""
import argparse
import json
import sys
import urllib.request


def outputs(stack):
    return {o["OutputKey"]: o["OutputValue"] for o in stack.get("Outputs", [])}


def collect(cfn):
    """Return (msp_outputs, {customer_id: outputs}) from the deployed stacks. Raises if the MSP stack is missing."""
    msp, customers = None, {}
    for page in cfn.get_paginator("describe_stacks").paginate():
        for st in page["Stacks"]:
            name = st["StackName"]
            if name == "NocMsp":
                msp = outputs(st)
            elif name.startswith("NocCustomer-"):
                customers[name[len("NocCustomer-"):]] = outputs(st)
    if msp is None:
        raise SystemExit("stack NocMsp not found in this region/account: deploy first (docs/DEPLOY.md step 2)")
    return msp, customers


def display_name(cid):
    return " ".join(w.capitalize() for w in cid.split("-"))


def body(cid, out, region):
    missing = [k for k in ("ReadRoleArn", "WriteRoleArn", "ExternalId") if k not in out]
    if missing:
        raise SystemExit(f"stack NocCustomer-{cid} is missing outputs {missing}")
    return {"id": cid, "name": display_name(cid), "read_role_arn": out["ReadRoleArn"], "write_role_arn": out["WriteRoleArn"],
            "external_id": out["ExternalId"], "region": region, "sla_resolution_minutes": 15,
            "baseline_mttr_minutes": 45, "cost_per_downtime_minute": 250}


def api_key(msp, secrets, given):
    if given:
        return given
    arn = msp.get("ApiKeySecretArn")
    if not arn:
        return ""           # stack was deployed with -c api_key=..., so the caller must pass --key
    return secrets.get_secret_value(SecretId=arn)["SecretString"]


def put(api, key, payload):
    req = urllib.request.Request(f"{api.rstrip('/')}/api/customers/{payload['id']}", data=json.dumps(payload).encode(), method="PUT",
                                 headers={"content-type": "application/json", "x-api-key": key})
    return urllib.request.urlopen(req, timeout=15).read().decode()


def main(argv=None):
    import boto3
    p = argparse.ArgumentParser()
    p.add_argument("--region", default=None); p.add_argument("--key", default="")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    cfn = boto3.client("cloudformation", region_name=a.region)
    region = cfn.meta.region_name
    msp, customers = collect(cfn)
    if not customers:
        raise SystemExit("no NocCustomer-* stacks found")
    key = api_key(msp, boto3.client("secretsmanager", region_name=a.region), a.key)
    if not key and not a.dry_run:
        raise SystemExit("this stack uses a plaintext key: pass --key")
    for cid, out in sorted(customers.items()):
        payload = body(cid, out, region)
        print(f"{cid}: read={payload['read_role_arn']}")
        if not a.dry_run:
            print("  ->", put(msp["ApiUrl"], key, payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
