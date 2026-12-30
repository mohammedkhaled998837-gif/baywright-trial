"""`bay stock expiry`: one item's stock going off soon."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
IN_TEN = f"{(TODAY + timedelta(days=10)).isoformat()}T23:59:59+00:00"


def test_one_item_lists_its_expiring_lots(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (IN_TEN,))
    payload = json.loads(invoke("--json", "stock", "expiry", "MILK-1").stdout)
    assert payload["sku"] == "MILK-1"
    assert payload["lots"] == 1
    assert payload["quantity"] == "10"
    assert payload["rows"][0]["lot"] == "L-1"
    printed = invoke("stock", "expiry", "MILK-1")
    assert "MILK-1: 1 lots, 10 expiring in 30 days" in printed.stdout


def test_an_item_with_nothing_expiring_says_so(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = '2027-12-01T00:00:00+00:00' WHERE code = 'L-1'")
    printed = invoke("stock", "expiry", "MILK-1")
    assert "MILK-1 has nothing expiring in the next 30 days" in printed.stdout


def test_another_items_lots_are_not_listed(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap")
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (IN_TEN,))
    payload = json.loads(invoke("--json", "stock", "expiry", "SOAP-1").stdout)
    assert payload["lots"] == 0
