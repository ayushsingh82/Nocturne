#!/usr/bin/env python3
"""Pre-flight: tells you which prerequisite for deploying is missing, and how to fix it. Changes nothing.

  python scripts/preflight.py [--region us-east-1] [--model-id <id>]

Run it with the backend venv (needs boto3). It does NOT start or query Docker (check `docker info` yourself)
and cannot check MSP/APN eligibility or credits (those are on the Devpost Rules page and the credits link).
"""
import argparse
import os
import shutil
import sys

import boto3
from botocore.exceptions import BotoCoreError, ClientError


def check_credentials(region):
    try:
        i = boto3.client("sts", region_name=region).get_caller_identity()
        return True, f"account {i['Account']}, {i['Arn'].split('/')[-1] if '/' in i['Arn'] else i['Arn']}", ""
    except (BotoCoreError, ClientError) as e:
        return False, type(e).__name__, "install the AWS CLI and run `aws configure` (or `aws sso login`), then re-run"


def check_bootstrap(region):
    try:
        v = boto3.client("ssm", region_name=region).get_parameter(Name="/cdk-bootstrap/hnb659fds/version")["Parameter"]["Value"]
        return True, f"CDK bootstrap version {v} in {region}", ""
    except ClientError as e:
        code = e.response["Error"]["Code"]
        return False, code, f"run `cd infra && npx aws-cdk@2 bootstrap aws://<account>/{region}`" if code == "ParameterNotFound" else "check IAM permissions for ssm:GetParameter"
    except BotoCoreError as e:
        return False, type(e).__name__, "fix credentials first"


def check_models(region, wanted):
    try:
        b = boto3.client("bedrock", region_name=region)
        profiles = [p["inferenceProfileId"] for p in b.list_inference_profiles().get("inferenceProfileSummaries", []) if "claude" in p["inferenceProfileId"].lower()]
        models = [m["modelId"] for m in b.list_foundation_models(byProvider="Anthropic").get("modelSummaries", [])]
    except (BotoCoreError, ClientError) as e:
        return False, type(e).__name__, "need bedrock:ListInferenceProfiles / ListFoundationModels, and Bedrock available in this region"
    ids = profiles + models
    shown = ", ".join(sorted(set(profiles))[:6] or sorted(models)[:6]) or "none found"
    if wanted:
        ok = wanted in ids
        return ok, f"{wanted} {'is listed' if ok else 'NOT listed'}; available Claude ids: {shown}", "" if ok else "set NOC_MODEL_ID / `-c model_id=` to one of the listed ids"
    return bool(ids), f"available Claude ids: {shown}", "set `-c model_id=<one of these>` when deploying (listing is not proof you may invoke it: run smoke_aws.py --check-model)"


def check_tools():
    out = []
    for t, hint in (("node", "install Node 20+"), ("npx", "comes with Node"), ("uv", "https://docs.astral.sh/uv/"), ("docker", "install Docker Desktop (daemon not checked here)")):
        out.append((f"tool: {t}", shutil.which(t) is not None, shutil.which(t) or "not found", hint))
    return out


def run(region, model_id):
    rows = []
    ok, d, f = check_credentials(region); rows.append(("AWS credentials", ok, d, f))
    if ok:
        rows.append(("CDK bootstrap", *check_bootstrap(region)))
        rows.append(("Bedrock models", *check_models(region, model_id)))
    else:
        rows += [("CDK bootstrap", False, "skipped", "needs credentials"), ("Bedrock models", False, "skipped", "needs credentials")]
    rows += check_tools()
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--region", default=os.getenv("AWS_REGION", "us-east-1"))
    p.add_argument("--model-id", default=os.getenv("NOC_MODEL_ID", ""))
    a = p.parse_args()
    rows = run(a.region, a.model_id)
    for name, ok, detail, fix in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {name:18} {detail}" + (f"\n      -> {fix}" if not ok and fix else ""))
    print("\nNot checked here: MSP/APN eligibility, credits, Docker daemon (`docker info`), repo sharing with testing@devpost.com and aws-msp@amazon.com.")
    sys.exit(0 if all(r[1] for r in rows if not r[0].startswith("tool: docker")) else 1)
