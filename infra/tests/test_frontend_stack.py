import json
import pathlib
import sys

import aws_cdk as cdk
from aws_cdk.assertions import Match, Template

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stacks.customer import CustomerStack  # noqa: E402
from stacks.frontend import FrontendStack  # noqa: E402
from stacks.msp import MspStack  # noqa: E402


def build(inject=False, api_key=""):
    app = cdk.App()
    msp = MspStack(app, "Msp", api_key=api_key, model_id="m")
    web = FrontendStack(app, "Web", api_url=msp.api_url, vpc=msp.vpc, api_key=api_key, api_key_secret=msp.api_key_secret, inject_key=inject)
    return app, msp, web


def container(tpl):
    td = next(iter(tpl.find_resources("AWS::ECS::TaskDefinition").values()))
    return td["Properties"]["ContainerDefinitions"][0]


def test_frontend_serves_on_3000_points_at_the_api_and_health_checks_the_root():
    _, _, web = build()
    t = Template.from_stack(web)
    c = container(t)
    env = {e["Name"]: e["Value"] for e in c["Environment"]}
    assert env["PORT"] == "3000" and env["HOSTNAME"] == "0.0.0.0"
    assert "NOC_API_URL" in env, "the proxy needs to know where the NOC API is"
    assert c["PortMappings"][0]["ContainerPort"] == 3000
    t.has_resource_properties("AWS::ElasticLoadBalancingV2::TargetGroup", {"HealthCheckPath": "/"})


def test_the_api_key_is_not_given_to_the_frontend_server_by_default():
    """Default: each user pastes the key. If the server held it, anyone opening the URL could approve fixes."""
    _, _, web = build()
    c = container(Template.from_stack(web))
    assert not any(e["Name"] == "NOC_API_KEY" for e in c["Environment"])
    assert "Secrets" not in c
    assert web.key_injected is False


def test_inject_key_uses_the_generated_secret_never_a_plaintext_env_var():
    _, _, web = build(inject=True)
    c = container(Template.from_stack(web))
    assert any(s["Name"] == "NOC_API_KEY" for s in c["Secrets"])
    assert not any(e["Name"] == "NOC_API_KEY" for e in c["Environment"])


def test_frontend_reuses_the_msp_vpc_instead_of_creating_a_second_one():
    _, _, web = build()
    assert not Template.from_stack(web).find_resources("AWS::EC2::VPC")


def test_every_docker_image_is_pinned_to_linux_amd64():
    """Fargate defaults to x86_64. Building on Apple Silicon would otherwise ship arm64 images that crash with 'exec format error'."""
    app, msp, _ = build()
    CustomerStack(app, "Cust", customer_id="acme-retail", msp_role_arn=msp.task_role_arn, external_id="e", msp_api_url=msp.api_url, msp_api_key="k")
    assembly = app.synth()
    images = []
    for f in pathlib.Path(assembly.directory).glob("*.assets.json"):
        images += list(json.loads(f.read_text()).get("dockerImages", {}).values())
    assert len(images) == 3, "backend, frontend and sample app"
    for img in images:
        assert img["source"].get("platform") == "linux/amd64", img["source"]
