"""The fill-rate report reads the shipment's own timestamp, not the order's."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from baywright.store import reports
from tests.conftest import Invoke

TODAY = datetime.now(tz=timezone.utc).date()
LATER_DAY = TODAY + timedelta(days=45)
LATER = f"{LATER_DAY.isoformat()}T09:00:00+00:00"


def seed_and_ship(invoke: Invoke) -> None:
    """A full flow on the fixture's own clock, ending in a shipment."""
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke(
        "location",
        "add",
        "--code",
        "A-01-01",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
    )
    invoke(
        "location",
        "add",
        "--code",
        "STAGE-1",
        "--aisle",
        "0",
        "--bay",
        "0",
        "--level",
        "0",
        "--capacity",
        "100",
        "--kind",
        "staging",
    )
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1", "--customer", "CUS-1")
    invoke("receipt", "add-line", "DN-1", "--item", "MILK-1", "--quantity", "10")
    invoke("receipt", "post", "DN-1")
    invoke("putaway", "place", "--item", "MILK-1", "--quantity", "10")
    invoke("order", "add", "--number", "SO-1", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-1", "--item", "MILK-1", "--quantity", "4")
    invoke("order", "open", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")


def test_a_shipment_belongs_to_the_day_it_happened(invoke: Invoke, database: Database) -> None:
    """Touching the order a month later must not move the shipment into that month."""
    seed_and_ship(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE outbound_order SET updated_at = ? WHERE number = 'SO-1'", (LATER,))
    with database.transaction() as tx:
        shipped_on = reports.fill_rate(tx, period_start=TODAY, period_end=TODAY + timedelta(days=1))
        touched_later = reports.fill_rate(
            tx, period_start=LATER_DAY, period_end=LATER_DAY + timedelta(days=1)
        )
    assert [order.number for order in shipped_on.orders] == ["SO-1"]
    assert shipped_on.shipped.format() == "4"
    assert touched_later.orders == []
