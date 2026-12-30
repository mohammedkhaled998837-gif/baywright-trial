"""`bay report expiry-by-place`: which shelves hold what goes off soon."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
IN_TEN = f"{(TODAY + timedelta(days=10)).isoformat()}T23:59:59+00:00"


def test_the_shelf_holding_the_expiring_stock_is_named(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (IN_TEN,))
    payload = json.loads(invoke("--json", "report", "expiry-by-place").stdout)
    assert payload["walk"] == 1
    place = payload["places"][0]
    assert place["place"] == "A-01-01"
    assert place["lots"] == 1
    assert place["quantity"] == "10"
    assert payload["quantity"] == "10"
    printed = invoke("report", "expiry-by-place")
    assert "1 places to walk, 10 expiring in 30 days" in printed.stdout


def test_nothing_expiring_says_so(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = '2027-12-01T00:00:00+00:00' WHERE code = 'L-1'")
    printed = invoke("report", "expiry-by-place")
    assert "nothing expires in the next 30 days" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (IN_TEN,))
    written = invoke("report", "expiry-by-place", "--csv", "-")
    assert written.stdout.splitlines()[0] == "PLACE,LOTS,QUANTITY,SOONEST"
    assert "A-01-01,1,10" in written.stdout
