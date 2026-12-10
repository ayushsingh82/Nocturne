"""The MSP control plane: the NOC backend API on Fargate behind an ALB.

State is in DynamoDB (survives redeploys). Run ONE API task: approval claims use an in-process lock.
HTTPS is optional: pass an ACM certificate ARN (and the domain it covers, pointed at the ALB by you).
"""
from aws_cdk import CfnOutput, RemovalPolicy, Stack, aws_dynamodb as ddb, aws_ec2 as ec2, aws_ecs as ecs
from aws_cdk import aws_secretsmanager as sm
from aws_cdk import aws_certificatemanager as acm, aws_ecs_patterns as ecsp, aws_elasticloadbalancingv2 as elbv2, aws_iam as iam
from aws_cdk import aws_ecr_assets as ecr_assets, aws_logs as logs
from constructs import Construct


class MspStack(Stack):
    def __init__(self, scope: Construct, cid: str, *, api_key: str = "", model_id: str, memory_id: str = "",
                 certificate_arn: str = "", domain_name: str = "", **kw):
        super().__init__(scope, cid, **kw)
        self.vpc = vpc = ec2.Vpc(self, "Vpc", max_azs=2, nat_gateways=0,
                      subnet_configuration=[ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24)])
        table = ddb.Table(self, "State", partition_key=ddb.Attribute(name="pk", type=ddb.AttributeType.STRING),
                          sort_key=ddb.Attribute(name="sk", type=ddb.AttributeType.STRING),
                          billing_mode=ddb.BillingMode.PAY_PER_REQUEST, removal_policy=RemovalPolicy.DESTROY)
        # API key: by default CloudFormation GENERATES it in Secrets Manager and ECS injects it, so it never appears in the
        # template, the context or the task definition. Passing api_key explicitly (-c api_key=) keeps the old plaintext path.
        self.api_key_secret = None if api_key else sm.Secret(
            self, "ApiKey", description="X-API-Key for the NOC API",
            generate_secret_string=sm.SecretStringGenerator(password_length=40, exclude_punctuation=True))
        env = {"NOC_STORE": "dynamodb", "NOC_DDB_TABLE": table.table_name, "NOC_TARGET": "aws", "NOC_AGENT_MODE": "bedrock", "NOC_MODEL_ID": model_id,
               "AWS_REGION": self.region, **({"NOC_API_KEY": api_key} if api_key else {})}
        if memory_id:
            env.update({"NOC_MEMORY": "agentcore", "NOC_MEMORY_ID": memory_id})
        svc = ecsp.ApplicationLoadBalancedFargateService(
            self, "Api", cluster=ecs.Cluster(self, "Cluster", vpc=vpc), cpu=512, memory_limit_mib=1024,
            desired_count=1, assign_public_ip=True, public_load_balancer=True,
            **({"certificate": acm.Certificate.from_certificate_arn(self, "Cert", certificate_arn),
                "protocol": elbv2.ApplicationProtocol.HTTPS, "redirect_http": True} if certificate_arn else {}),
            min_healthy_percent=100, max_healthy_percent=200, circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            task_image_options=ecsp.ApplicationLoadBalancedTaskImageOptions(
                image=ecs.ContainerImage.from_asset("../backend", platform=ecr_assets.Platform.LINUX_AMD64), container_port=8000, environment=env,
                secrets=({"NOC_API_KEY": ecs.Secret.from_secrets_manager(self.api_key_secret)} if self.api_key_secret else None),
                log_driver=ecs.LogDriver.aws_logs(stream_prefix="noc-api", log_retention=logs.RetentionDays.ONE_WEEK)))
        svc.target_group.configure_health_check(path="/healthz")

        role = svc.task_definition.task_role
        table.grant_read_write_data(role)
        role.add_to_policy(iam.PolicyStatement(actions=["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"], resources=["*"]))
        role.add_to_policy(iam.PolicyStatement(actions=["sts:AssumeRole"], resources=["arn:aws:iam::*:role/noc-read-*", "arn:aws:iam::*:role/noc-write-*"]))
        role.add_to_policy(iam.PolicyStatement(actions=["bedrock-agentcore:CreateEvent", "bedrock-agentcore:RetrieveMemoryRecords",
                                                        "bedrock-agentcore:ListEvents"], resources=["*"]))
        self.task_role_arn = role.role_arn
        # With a certificate the URL must be the DOMAIN on the certificate (the ALB DNS name would fail TLS verification).
        self.api_url = (f"https://{domain_name}" if certificate_arn and domain_name
                        else "https://" + svc.load_balancer.load_balancer_dns_name if certificate_arn
                        else "http://" + svc.load_balancer.load_balancer_dns_name)
        CfnOutput(self, "ApiUrl", value=self.api_url)
        CfnOutput(self, "TaskRoleArn", value=role.role_arn)
        if self.api_key_secret:
            CfnOutput(self, "ApiKeySecretArn", value=self.api_key_secret.secret_arn,
                      description="aws secretsmanager get-secret-value --secret-id <this> --query SecretString --output text")
