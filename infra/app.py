#!/usr/bin/env python3
"""CDK app. Deploy order: MSP stack first (its outputs feed the customer stacks).

  one account:  cdk deploy --all -c external_id_acme-retail=... (the API key is generated in Secrets Manager; add -c api_key=... only to supply your own) -c external_id_globex-fintech=...
                (customer stacks pick up the MSP role ARN and API URL from the MSP stack automatically)
  frontend:     deployed too (NocFrontend); skip with -c frontend=false. The browser supplies the API key unless -c frontend_inject_key=true (demo only)
  HTTPS (optional): add -c certificate_arn=<ACM arn> -c domain_name=<name on the cert>, then point that name at the ALB
  cross-account: deploy NocMsp, then each customer stack in its own account with
                -c msp_role_arn=<TaskRoleArn> -c msp_api_url=<ApiUrl>
"""
import aws_cdk as cdk

from stacks.customer import CustomerStack
from stacks.frontend import FrontendStack
from stacks.msp import MspStack

app = cdk.App()
ctx = app.node.try_get_context
api_key = ctx("api_key") or ""     # empty = generate the key in Secrets Manager (recommended)
model_id = ctx("model_id") or "us.anthropic.claude-sonnet-4-5-20250929-v1:0"   # verify it is enabled in your account/region

msp = MspStack(app, "NocMsp", api_key=api_key, model_id=model_id, memory_id=ctx("memory_id") or "",
               certificate_arn=ctx("certificate_arn") or "", domain_name=ctx("domain_name") or "")
if ctx("certificate_arn") and not ctx("domain_name"):
    cdk.Annotations.of(msp).add_warning("certificate_arn without domain_name: forwarders would call the ALB DNS name and fail TLS verification; pass -c domain_name=<name on the certificate> and point it at the ALB")

for cust in (ctx("customers") or "acme-retail,globex-fintech").split(","):
    ext = ctx(f"external_id_{cust}")
    stack = CustomerStack(app, f"NocCustomer-{cust}", customer_id=cust,
                          msp_role_arn=ctx("msp_role_arn") or msp.task_role_arn,
                          external_id=ext or f"noc-{cust}-extid-change-me",
                          msp_api_url=ctx("msp_api_url") or msp.api_url, msp_api_key=api_key,
                          msp_api_key_secret=msp.api_key_secret)
    if not ext:
        cdk.Annotations.of(stack).add_warning(f"using a guessable default ExternalId; pass -c external_id_{cust}=<random>")

# The Next.js frontend (skip with -c frontend=false). Needs the MSP stack's API URL; the key is only injected on request.
if (ctx("frontend") or "true") != "false":
    inject = (ctx("frontend_inject_key") or "false") == "true"
    web = FrontendStack(app, "NocFrontend", api_url=ctx("msp_api_url") or msp.api_url, vpc=msp.vpc, api_key=api_key,
                        api_key_secret=msp.api_key_secret, inject_key=inject)
    if inject:
        cdk.Annotations.of(web).add_warning("frontend_inject_key=true: anyone who can open the frontend URL can approve and reject fixes. Use only for a sandbox demo.")
app.synth()
