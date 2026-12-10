from ..config import Settings
from ..store import Store
from .base import Target


def make_target(settings: Settings, store: Store) -> Target:
    if settings.target == "aws":
        from .aws import AwsTarget
        return AwsTarget(settings, store.get_customer)
    from .simulated import SimulatedTarget
    return SimulatedTarget()
