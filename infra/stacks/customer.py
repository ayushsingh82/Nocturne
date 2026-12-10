"""One customer environment: the workload the NOC agent watches, plus everything it needs.

  ECS Fargate service (sample app) behind an ALB, alarms named noc-<service>-*, a Lambda that forwards
  alarm state changes to the MSP backend, and the two cross-account roles (read-only, narrow write).
Conventions here match backend/docs/aws-setup.md and backend/src/noc/targets/aws.py.
"""
from aws_cdk import CfnOutput, Duration, Stack, aws_cloudwatch as cw, aws_ec2 as ec2, aws_ecs as ecs
from aws_cdk import aws_ecs_patterns as ecsp, aws_events as events, aws_events_targets as targets
from aws_cdk import aws_iam as iam, aws_lambda as lambda_, aws_logs as logs, aws_secretsmanager as sm, aws_ecr_assets as ecr_assets
from constructs import Construct


class CustomerStack(Stack):
    def __init__(self, scope: Construct, cid: str, *, customer_id: str, msp_role_arn: str, external_id: str,
                 msp_api_url: str, msp_api_key: str = "", msp_api_key_secret=None, **kw):
        super().__init__(scope, cid, **kw)
        service_name = f"{customer_id}-orders"
        cluster_name = customer_id
        self.resource_id = f"{cluster_name}/{service_name}"

        vpc = ec2.Vpc(self, "Vpc", max_azs=2, nat_gateways=0,
                      subnet_configuration=[ec2.SubnetConfiguration(name="public", subnet_type=ec2.SubnetType.PUBLIC, cidr_mask=24)])
        cluster = ecs.Cluster(self, "Cluster", cluster_name=cluster_name, vpc=vpc)
        log_group = logs.LogGroup(self, "Logs", log_group_name=f"/ecs/{service_name}", retention=logs.RetentionDays.ONE_WEEK)

        svc = ecsp.ApplicationLoadBalancedFargateService(
            self, "Service", cluster=cluster, service_name=service_name, cpu=256, memory_limit_mib=512,
            desired_count=2, assign_public_ip=True, public_load_balancer=True,
            min_healthy_percent=100, max_healthy_percent=200,
            circuit_breaker=ecs.DeploymentCircuitBreaker(rollback=True),
            task_image_options=ecsp.ApplicationLoadBalancedTaskImageOptions(
                image=ecs.ContainerImage.from_asset("../sample-app", platform=ecr_assets.Platform.LINUX_AMD64), container_port=8080,
                environment={"SERVICE_NAME": service_name, "APP_VERSION": "v1", "MEM_LIMIT_MB": "512"},   # SERVICE_NAME is the NOC/App metric dimension the AWS target queries
                log_driver=ecs.LogDriver.aws_logs(stream_prefix="app", log_group=log_group)))
        svc.target_group.configure_health_check(path="/health", interval=Duration.seconds(15))

        # Alarms: names MUST start with noc-<service>- (the AWS target verifies fixes through them).
        def alarm(suffix: str, metric: cw.IMetric, threshold: float, desc: str) -> cw.Alarm:
            return cw.Alarm(self, f"Alarm-{suffix}", alarm_name=f"noc-{service_name}-{suffix}", metric=metric,
                            threshold=threshold, evaluation_periods=1, datapoints_to_alarm=1,
                            comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
                            treat_missing_data=cw.TreatMissingData.NOT_BREACHING, alarm_description=desc)

        one_min = Duration.minutes(1)
        alarms = [
            alarm("memory", svc.service.metric_memory_utilization(period=one_min), 85, "Memory above 85%"),
            alarm("cpu", svc.service.metric_cpu_utilization(period=one_min), 80, "CPU above 80%"),
            alarm("5xx", cw.Metric(namespace="NOC/App", metric_name="5xxErrorRate", statistic="Average", period=one_min,
                                   dimensions_map={"ServiceName": service_name}), 5, "5xx error rate above 5%"),
        ]

        fn = lambda_.Function(self, "Forwarder", runtime=lambda_.Runtime.PYTHON_3_12, handler="forwarder.handler",
                              code=lambda_.Code.from_asset("lambda"), timeout=Duration.seconds(15),
                              environment={"CUSTOMER_ID": customer_id, "RESOURCE_ID": self.resource_id, "MSP_API_URL": msp_api_url,
                                           **({"MSP_API_KEY_SECRET_ARN": msp_api_key_secret.secret_arn} if msp_api_key_secret else {"MSP_API_KEY": msp_api_key})})
        if msp_api_key_secret:   # same-account only; for a customer in another account pass -c api_key (plaintext) or share the secret
            msp_api_key_secret.grant_read(fn)
        events.Rule(self, "AlarmToMsp", event_pattern=events.EventPattern(
            source=["aws.cloudwatch"], detail_type=["CloudWatch Alarm State Change"],
            detail={"alarmName": [{"prefix": f"noc-{service_name}-"}], "state": {"value": ["ALARM"]}}),
            targets=[targets.LambdaFunction(fn)])

        # Cross-account roles for the MSP backend. ExternalId stops another tenant tricking the MSP into acting here.
        def role(kind: str) -> iam.Role:
            return iam.Role(self, f"Role-{kind}", role_name=f"noc-{kind}-{customer_id}",
                            assumed_by=iam.ArnPrincipal(msp_role_arn), external_ids=[external_id],
                            max_session_duration=Duration.hours(1))
        read = role("read")
        read.add_to_policy(iam.PolicyStatement(actions=["cloudwatch:GetMetricData", "cloudwatch:DescribeAlarms"], resources=["*"]))
        read.add_to_policy(iam.PolicyStatement(actions=["logs:FilterLogEvents"], resources=[log_group.log_group_arn + ":*", log_group.log_group_arn]))
        read.add_to_policy(iam.PolicyStatement(actions=["ecs:DescribeServices", "ecs:ListTaskDefinitions"], resources=["*"]))

        write = role("write")
        write.add_to_policy(iam.PolicyStatement(actions=["ecs:UpdateService"], resources=[svc.service.service_arn]))
        write.add_to_policy(iam.PolicyStatement(actions=["ecs:DescribeServices", "ecs:ListTaskDefinitions"], resources=["*"]))
        write.add_to_policy(iam.PolicyStatement(
            actions=["iam:PassRole"], resources=[svc.task_definition.task_role.role_arn, svc.task_definition.execution_role.role_arn],
            conditions={"StringEquals": {"iam:PassedToService": "ecs-tasks.amazonaws.com"}}))

        CfnOutput(self, "ResourceId", value=self.resource_id)
        CfnOutput(self, "AppUrl", value="http://" + svc.load_balancer.load_balancer_dns_name)
        CfnOutput(self, "ReadRoleArn", value=read.role_arn)
        CfnOutput(self, "WriteRoleArn", value=write.role_arn)
        CfnOutput(self, "ExternalId", value=external_id)
        self.alarm_names = [a.alarm_name for a in alarms]
