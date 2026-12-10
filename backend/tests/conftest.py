import boto3
import pytest
from moto import mock_aws

from noc.analytics import Analytics
from noc.config import Settings
from noc.seed import seed_customers
from noc.store import Store
from noc.store_dynamodb import DynamoStore
from noc.targets.simulated import SimulatedTarget
from noc.workflow import Workflow


def new_dynamo_store() -> DynamoStore:
    ddb = boto3.resource("dynamodb", region_name="us-east-1")
    t = ddb.create_table(TableName="noc", BillingMode="PAY_PER_REQUEST",
                         KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
                         AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}])
    return DynamoStore("noc", table=t)


@pytest.fixture(params=["sqlite", "dynamodb"])
def env(request, monkeypatch):
    """Every test using `env` runs against both stores, proving they behave identically."""
    settings = Settings(db_path=":memory:", agent_mode="offline")
    if request.param == "dynamodb":
        for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
            monkeypatch.setenv(k, "x")
        monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
        with mock_aws():
            yield _build(settings, new_dynamo_store())
    else:
        yield _build(settings, Store(":memory:"))


def _build(settings, store):
    seed_customers(store)
    target = SimulatedTarget()
    wf = Workflow(settings, store, target)
    return type("Env", (), {"settings": settings, "store": store, "target": target, "wf": wf, "analytics": Analytics(store)})


def fire(env, fault, customer="acme-retail", resource="orders-service"):
    alert = env.target.inject(customer, resource, fault)
    inc = env.wf.ingest(alert)
    return env.wf.run(inc.id)
