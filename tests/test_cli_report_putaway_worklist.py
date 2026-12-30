"""`bay report putaway-worklist`: the lines still waiting for a shelf."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
LATER = (TODAY + timedelta(days=4)).isoformat()


def test_a_fully_placed_receipt_leaves_no_work(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "putaway-worklist").stdout)
    assert payload["lines"] == 0
    assert payload["outstanding"] == "0"
    assert payload["oldest"] is None
    printed = invoke("report", "putaway-worklist")
    assert "every posted line has reached a shelf" in printed.stdout


def test_a_partly_placed_receipt_leaves_the_rest(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE stock_move SET quantity_milli = 6000"
            " WHERE reference_type = 'putaway' AND quantity_milli > 0"
        )
    payload = json.loads(invoke("--json", "report", "putaway-worklist", "--as-of", LATER).stdout)
    assert payload["lines"] == 1
    line = payload["work"][0]
    assert line["number"] == "DN-1"
    assert line["sku"] == "MILK-1"
    assert line["lot"] == "L-1"
    assert line["claimed"] == "10"
    assert line["placed"] == "6"
    assert line["outstanding"] == "4"
    printed = invoke("report", "putaway-worklist", "--as-of", LATER)
    assert "1 lines waiting, 4 in total" in printed.stdout


def test_an_unplaced_receipt_shows_its_whole_quantity(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "report", "putaway-worklist").stdout)
    assert payload["work"][0]["placed"] == "0"
    assert payload["work"][0]["outstanding"] == "10"


def test_the_worklist_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    written = invoke("report", "putaway-worklist", "--csv", "-")
    assert written.stdout.splitlines()[0] == "NUMBER,POSTED,AGE,SKU,LOT,CLAIMED,PLACED,LEFT"
    assert "DN-1" in written.stdout


def test_a_draft_receipt_is_not_work(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "3",
        "--expires",
        "2027-01-15",
    )
    payload = json.loads(invoke("--json", "report", "putaway-worklist").stdout)
    assert payload["receipts"] == 1
    assert payload["lines"] == 0
