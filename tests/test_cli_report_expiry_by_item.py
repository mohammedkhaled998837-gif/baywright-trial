"""`bay report expiry-by-item`: which items are about to go off."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
IN_TEN = f"{(TODAY + timedelta(days=10)).isoformat()}T23:59:59+00:00"


def test_the_item_about_to_go_off_is_named(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (IN_TEN,))
    payload = json.loads(invoke("--json", "report", "expiry-by-item").stdout)
    item = payload["items"][0]
    assert item["sku"] == "MILK-1"
    assert item["lots"] == 1
    assert item["quantity"] == "10"
    assert payload["quantity"] == "10"
    printed = invoke("report", "expiry-by-item")
    assert "1 items expiring in 30 days, 10 in total" in printed.stdout


def test_nothing_expiring_says_so(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = '2027-12-01T00:00:00+00:00' WHERE code = 'L-1'")
    printed = invoke("report", "expiry-by-item")
    assert "nothing expires in the next 30 days" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (IN_TEN,))
    written = invoke("report", "expiry-by-item", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,LOTS,QUANTITY,SOONEST"
    assert "MILK-1,1,10" in written.stdout
