from .models import Customer
from .store import Store

DEMO_CUSTOMERS = [
    Customer(id="acme-retail", name="Acme Retail", tier="premium", sla_resolution_minutes=15,
             baseline_mttr_minutes=45, cost_per_downtime_minute=250),
    Customer(id="globex-fintech", name="Globex Fintech", tier="standard", sla_resolution_minutes=30,
             baseline_mttr_minutes=60, cost_per_downtime_minute=400),
]


def seed_customers(store: Store) -> None:
    for c in DEMO_CUSTOMERS:
        if store.get_customer(c.id) is None:
            store.upsert_customer(c)
