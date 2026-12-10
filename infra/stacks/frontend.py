"""The Next.js frontend on Fargate behind an ALB. It proxies /api/* to the NOC API (see frontend/src/app/api/[...path]/route.ts).

SECURITY: by default the browser supplies the API key (a user pastes it into the page) and the proxy just forwards it.
`inject_key=True` puts the key on the frontend SERVER so nobody needs to paste it, but then ANYONE who can open the frontend
URL can approve and reject fixes. Use it only for a public demo pointed at a sandbox, never for a real customer account.
"""
from aws_cdk import CfnOutput, Stack, aws_ec2 as ec2, aws_ecr_assets as ecr_assets, aws_ecs as ecs
from aws_cdk import aws_ecs_patterns as ecsp, aws_logs as logs
from constructs import Construct


class FrontendStack(Stack):
    def __init__(self, scope: Construct, cid: str, *, api_url: str, vpc: ec2.IVpc | None = None, api_key: str = "",
                 api_key_secret=None, inject_key: bool = False, **kw):
        super().__init__(scope, cid, **kw)
        vpc = vpc or ec2.Vpc(self, "Vpc", max_azs=2, nat_gateways=0,
                             subnet_configuration=[ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24)])
        env = {"NOC_API_URL": api_url, "PORT": "3000", "HOSTNAME": "0.0.0.0"}
        secrets = None
        if inject_key:
            if api_key_secret is not None:
                secrets = {"NOC_API_KEY": ecs.Secret.from_secrets_manager(api_key_secret)}
            elif api_key:
                env["NOC_API_KEY"] = api_key
        svc = ecsp.ApplicationLoadBalancedFargateService(
            self, "Web", cluster=ecs.Cluster(self, "Cluster", vpc=vpc), cpu=256, memory_limit_mib=512,
            desired_count=1, assign_public_ip=True, public_load_balancer=True,
            min_healthy_percent=100, max_healthy_percent=200, circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            task_image_options=ecsp.ApplicationLoadBalancedTaskImageOptions(
                image=ecs.ContainerImage.from_asset("../frontend", platform=ecr_assets.Platform.LINUX_AMD64), container_port=3000,
                environment=env, secrets=secrets,
                log_driver=ecs.LogDriver.aws_logs(stream_prefix="noc-web", log_retention=logs.RetentionDays.ONE_WEEK)))
        svc.target_group.configure_health_check(path="/", healthy_http_codes="200")
        self.web_url = "http://" + svc.load_balancer.load_balancer_dns_name
        self.key_injected = inject_key
        CfnOutput(self, "FrontendUrl", value=self.web_url)
