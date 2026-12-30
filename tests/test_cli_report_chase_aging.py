"""`bay report chase-aging`: how long stock has waited for a shelf."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()


def _unplaced(invoke: Invoke, database: Database) -> None:
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")


def test_a_same_day_wait_sits_in_the_first_band(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    _unplaced(invoke, database)
    payload = json.loads(invoke("--json", "report", "chase-aging").stdout)
    bands = {band["label"]: band for band in payload["bands"]}
    assert bands["same day"]["lines"] == 1
    assert bands["same day"]["quantity"] == "10"
    assert payload["worst"] == "same day"
    printed = invoke("report", "chase-aging")
    assert "1 lines waiting, 10 in total, oldest same day" in printed.stdout


def test_an_old_wait_lands_in_the_last_band(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    _unplaced(invoke, database)
    later = (TODAY + timedelta(days=45)).isoformat()
    payload = json.loads(invoke("--json", "report", "chase-aging", "--as-of", later).stdout)
    bands = {band["label"]: band for band in payload["bands"]}
    assert bands["over 30 days"]["lines"] == 1
    assert payload["worst"] == "over 30 days"


def test_a_week_old_wait_lands_in_the_middle_band(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    _unplaced(invoke, database)
    later = (TODAY + timedelta(days=4)).isoformat()
    payload = json.loads(invoke("--json", "report", "chase-aging", "--as-of", later).stdout)
    bands = {band["label"]: band for band in payload["bands"]}
    assert bands["2-7 days"]["lines"] == 1


def test_nothing_waiting_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "chase-aging")
    assert "nothing is waiting for a shelf" in printed.stdout


def test_the_bands_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    _unplaced(invoke, database)
    written = invoke("report", "chase-aging", "--csv", "-")
    assert written.stdout.splitlines()[0] == "BAND,LINES,QUANTITY"
    assert "same day,1,10" in written.stdout
