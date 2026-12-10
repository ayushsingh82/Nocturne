"""scripts/inject.py register_bad_revision against moto (does not prove real-ECS behaviour)."""
import importlib.util
import pathlib

import boto3
from moto import mock_aws

spec = importlib.util.spec_from_file_location("inject", pathlib.Path(__file__).resolve().parents[2] / "scripts" / "inject.py")
inject = importlib.util.module_from_spec(spec); spec.loader.exec_module(inject)


def test_bad_revision_copies_definition_sets_env_and_deploys(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x"); monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        ecs = boto3.client("ecs"); ecs.create_cluster(clusterName="c")
        ecs.register_task_definition(family="o", cpu="256", memory="512", containerDefinitions=[
            {"name": "app", "image": "x", "memory": 512, "environment": [{"name": "SERVICE_NAME", "value": "o"}, {"name": "APP_VERSION", "value": "v1"}]}])
        ecs.create_service(cluster="c", serviceName="o", taskDefinition="o:1", desiredCount=1)
        arn = inject.register_bad_revision(ecs, "c", "o")
        assert arn.endswith("o:2")
        env = {e["name"]: e["value"] for e in ecs.describe_task_definition(taskDefinition=arn)["taskDefinition"]["containerDefinitions"][0]["environment"]}
        assert env == {"SERVICE_NAME": "o", "APP_VERSION": "v2", "BAD_RELEASE": "1"}
        assert ecs.describe_services(cluster="c", services=["o"])["services"][0]["taskDefinition"].endswith("o:2")
        # revision 1 (the previous, good one) still exists, which is what the agent's rollback targets
        assert any(a.endswith("o:1") for a in ecs.list_task_definitions(familyPrefix="o")["taskDefinitionArns"])
