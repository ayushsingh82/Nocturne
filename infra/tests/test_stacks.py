import json
import pathlib
import sys

import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stacks.customer import CustomerStack  # noqa: E402
from stacks.msp import MspStack  # noqa: E402


def build():
    app = cdk.App()
    msp = MspStack(app, "Msp", api_key="k", model_id="m")
    cust = CustomerStack(app, "Cust", customer_id="acme-retail", msp_role_arn=msp.task_role_arn,
                         external_id="ext-1", msp_api_url=msp.api_url, msp_api_key="k")
    return Template.from_stack(msp), Template.from_stack(cust)


def test_alarms_follow_the_naming_and_dimension_conventions_the_aws_target_relies_on():
    _, c = build()
    names = [a["Properties"]["AlarmName"] for a in c.find_resources("AWS::CloudWatch::Alarm").values()]
    assert sorted(names) == ["noc-acme-retail-orders-5xx", "noc-acme-retail-orders-cpu", "noc-acme-retail-orders-memory"]
    c.has_resource_properties("AWS::CloudWatch::Alarm", {
        "AlarmName": "noc-acme-retail-orders-5xx", "Namespace": "NOC/App",
        "Dimensions": [{"Name": "ServiceName", "Value": "acme-retail-orders"}]})   # == the service name AwsTarget queries
    c.has_resource_properties("AWS::ECS::TaskDefinition", {"ContainerDefinitions": [Match.object_like({
        "Environment": Match.array_with([{"Name": "SERVICE_NAME", "Value": "acme-retail-orders"}])})]})
    c.has_resource_properties("AWS::Logs::LogGroup", {"LogGroupName": "/ecs/acme-retail-orders"})
    c.has_resource_properties("AWS::ECS::Service", {"ServiceName": "acme-retail-orders"})
    c.has_resource_properties("AWS::ECS::Cluster", {"ClusterName": "acme-retail"})


def test_cross_account_roles_require_external_id_and_write_is_narrow():
    _, c = build()
    roles = c.find_resources("AWS::IAM::Role", {"Properties": {"RoleName": Match.string_like_regexp("noc-(read|write)-.*")}})
    assert len(roles) == 2
    for r in roles.values():
        assert r["Properties"]["AssumeRolePolicyDocument"]["Statement"][0]["Condition"] == {"StringEquals": {"sts:ExternalId": "ext-1"}}
    pols = c.find_resources("AWS::IAM::Policy")
    write = next(p for p in pols.values() if any(
        "ecs:UpdateService" in json.dumps(s["Action"]) for s in p["Properties"]["PolicyDocument"]["Statement"]))
    update = next(s for s in write["Properties"]["PolicyDocument"]["Statement"] if "ecs:UpdateService" in json.dumps(s["Action"]))
    assert update["Resource"] != "*", "UpdateService must be scoped to the one service"
    for p in pols.values():  # the read role must never get write actions
        if "noc-read" in json.dumps(p["Properties"]["Roles"]):
            assert "ecs:UpdateService" not in json.dumps(p["Properties"]["PolicyDocument"])


def test_alarm_events_are_routed_to_the_forwarder():
    _, c = build()
    c.has_resource_properties("AWS::Events::Rule", {"EventPattern": Match.object_like({
        "source": ["aws.cloudwatch"], "detail-type": ["CloudWatch Alarm State Change"]})})
    c.has_resource_properties("AWS::Lambda::Function", {"Environment": {"Variables": Match.object_like({
        "CUSTOMER_ID": "acme-retail", "RESOURCE_ID": "acme-retail/acme-retail-orders"})}})


def test_msp_task_role_can_only_assume_noc_roles():
    m, _ = build()
    doc = json.dumps([p["Properties"]["PolicyDocument"] for p in m.find_resources("AWS::IAM::Policy").values()])
    assert "arn:aws:iam::*:role/noc-read-*" in doc and "arn:aws:iam::*:role/noc-write-*" in doc
    assert '"Resource": "*"' not in json.dumps(
        [s for p in m.find_resources("AWS::IAM::Policy").values() for s in p["Properties"]["PolicyDocument"]["Statement"]
         if "sts:AssumeRole" in json.dumps(s["Action"])])
    m.has_resource_properties("AWS::ElasticLoadBalancingV2::TargetGroup", {"HealthCheckPath": "/healthz"})


def test_msp_state_is_in_dynamodb_and_wired_to_the_api():
    m, _ = build()
    m.has_resource_properties("AWS::DynamoDB::Table", {
        "KeySchema": [{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
        "BillingMode": "PAY_PER_REQUEST"})
    m.has_resource_properties("AWS::ECS::TaskDefinition", {"ContainerDefinitions": [Match.object_like({
        "Environment": Match.array_with([{"Name": "NOC_STORE", "Value": "dynamodb"}])})]})


def test_https_is_optional_and_redirects_http_when_a_certificate_is_given():
    app = cdk.App()
    plain = Template.from_stack(MspStack(app, "P", api_key="k", model_id="m"))
    assert not [l for l in plain.find_resources("AWS::ElasticLoadBalancingV2::Listener").values() if l["Properties"]["Port"] == 443]
    app2 = cdk.App()
    st = MspStack(app2, "S", api_key="k", model_id="m", certificate_arn="arn:aws:acm:us-east-1:111122223333:certificate/abc", domain_name="noc.example.com")
    assert st.api_url == "https://noc.example.com"
    t = Template.from_stack(st)
    t.has_resource_properties("AWS::ElasticLoadBalancingV2::Listener", {"Port": 443, "Protocol": "HTTPS"})
    t.has_resource_properties("AWS::ElasticLoadBalancingV2::Listener", {"Port": 80, "DefaultActions": [Match.object_like({"Type": "redirect"})]})


def build_secret_mode():
    app = cdk.App()
    msp = MspStack(app, "Msp", model_id="m")                      # no api_key -> generated in Secrets Manager
    cust = CustomerStack(app, "Cust", customer_id="acme-retail", msp_role_arn=msp.task_role_arn, external_id="ext-1",
                         msp_api_url=msp.api_url, msp_api_key_secret=msp.api_key_secret)
    return Template.from_stack(msp), Template.from_stack(cust)


def test_generated_api_key_never_appears_in_templates_and_is_injected_as_a_container_secret():
    m, c = build_secret_mode()
    m.has_resource_properties("AWS::SecretsManager::Secret", {"GenerateSecretString": Match.object_like({"PasswordLength": 40})})
    td = json.dumps(m.find_resources("AWS::ECS::TaskDefinition"))
    cd = m.find_resources("AWS::ECS::TaskDefinition")
    container = next(iter(cd.values()))["Properties"]["ContainerDefinitions"][0]
    assert any(s["Name"] == "NOC_API_KEY" for s in container["Secrets"])
    assert not any(e["Name"] == "NOC_API_KEY" for e in container["Environment"]), "the key must not be a plain environment variable"
    assert "CHANGE-ME" not in td
    lam = next(iter(c.find_resources("AWS::Lambda::Function").values()))["Properties"]["Environment"]["Variables"]
    assert "MSP_API_KEY_SECRET_ARN" in lam and "MSP_API_KEY" not in lam
    assert "secretsmanager:GetSecretValue" in json.dumps(c.find_resources("AWS::IAM::Policy"))


def test_plaintext_key_path_still_works_when_supplied():
    m, c = build()
    assert not m.find_resources("AWS::SecretsManager::Secret")
    lam = next(iter(c.find_resources("AWS::Lambda::Function").values()))["Properties"]["Environment"]["Variables"]
    assert lam.get("MSP_API_KEY") == "k"
