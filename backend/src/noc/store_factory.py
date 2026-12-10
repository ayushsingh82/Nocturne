import os

from .config import Settings


def make_store(settings: Settings):
    """NOC_STORE=dynamodb (+ NOC_DDB_TABLE) for the production store; default is local SQLite."""
    if os.getenv("NOC_STORE", "sqlite") == "dynamodb":
        from .store_dynamodb import DynamoStore
        return DynamoStore(os.environ["NOC_DDB_TABLE"], settings.region)
    from .store import Store
    return Store(settings.db_path)
