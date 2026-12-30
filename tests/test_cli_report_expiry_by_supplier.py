"""`bay report expiry-by-supplier`: whose stock is about to go off."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
IN_TEN = f"{(TODAY + timedelta(days=10)).isoformat()}T23:59:59+00:00"


def _expiring(invoke: Invoke, database: Database) -> None:
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (IN_TEN,))


def test_the_supplier_of_the_expiring_stock_is_named(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    _expiring(invoke, database)
    payload = json.loads(invoke("--json", "report", "expiry-by-supplier").stdout)
    supplier = payload["suppliers"][0]
    assert supplier["supplier"] == "SUP-1"
    assert supplier["lots"] == 1
    assert supplier["quantity"] == "10"
    assert payload["quantity"] == "10"
    printed = invoke("report", "expiry-by-supplier")
    assert "1 suppliers with stock expiring in 30 days" in printed.stdout


def test_a_lot_with_no_supplier_is_counted_under_nobody(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    _expiring(invoke, database)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET supplier_id = NULL WHERE code = 'L-1'")
    payload = json.loads(invoke("--json", "report", "expiry-by-supplier").stdout)
    assert payload["suppliers"][0]["supplier"] == "no supplier"
    assert payload["suppliers"][0]["quantity"] == "10"


def test_nothing_expiring_says_so(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = '2027-12-01T00:00:00+00:00' WHERE code = 'L-1'")
    printed = invoke("report", "expiry-by-supplier")
    assert "nothing expires in the next 30 days" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    _expiring(invoke, database)
    written = invoke("report", "expiry-by-supplier", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SUPPLIER,LOTS,QUANTITY,SOONEST"
    assert "SUP-1,1,10" in written.stdout
