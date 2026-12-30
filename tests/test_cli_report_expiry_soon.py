"""`bay report expiry-soon`: stock that goes off soon."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
IN_TEN = (TODAY + timedelta(days=10)).isoformat()
FAR = (TODAY + timedelta(days=200)).isoformat()


def test_a_lot_expiring_soon_is_listed_with_its_place(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (f"{IN_TEN}T23:59:59+00:00",)
        )
    payload = json.loads(invoke("--json", "report", "expiry-soon").stdout)
    assert payload["lots"] == 1
    row = payload["rows"][0]
    assert row["sku"] == "MILK-1"
    assert row["lot"] == "L-1"
    assert row["place"] == "A-01-01"
    assert row["days_left"] == 10
    printed = invoke("report", "expiry-soon")
    assert "1 lots expire in the next 30 days" in printed.stdout


def test_a_lot_further_out_is_outside_the_window(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (f"{FAR}T23:59:59+00:00",))
    printed = invoke("report", "expiry-soon")
    assert "nothing expires in the next 30 days" in printed.stdout
    wide = json.loads(invoke("--json", "report", "expiry-soon", "--days", "400").stdout)
    assert wide["lots"] == 1


def test_a_lot_with_no_expiry_is_left_out(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET expires_at = NULL WHERE code = 'L-1'")
    payload = json.loads(invoke("--json", "report", "expiry-soon", "--days", "400").stdout)
    assert payload["lots"] == 0


def test_a_lot_already_expired_by_the_read_day_is_left_out(
    invoke: Invoke, database: Database
) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (f"{IN_TEN}T23:59:59+00:00",)
        )
    later = (TODAY + timedelta(days=365)).isoformat()
    payload = json.loads(
        invoke("--json", "report", "expiry-soon", "--days", "400", "--as-of", later).stdout
    )
    assert payload["lots"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE lot SET expires_at = ? WHERE code = 'L-1'", (f"{IN_TEN}T23:59:59+00:00",)
        )
    written = invoke("report", "expiry-soon", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,LOT,PLACE,QUANTITY,EXPIRES,DAYS"
    assert "MILK-1,L-1,A-01-01" in written.stdout
