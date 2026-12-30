"""`bay report receipt-gaps-by-item`: which item keeps disagreeing."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_matched_receipt_leaves_no_item(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "receipt-gaps-by-item").stdout)
    assert payload["items"] == []
    printed = invoke("report", "receipt-gaps-by-item")
    assert "no item disagrees with the ledger" in printed.stdout


def test_a_gap_is_attributed_to_its_item(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    payload = json.loads(invoke("--json", "report", "receipt-gaps-by-item").stdout)
    item = payload["items"][0]
    assert item["sku"] == "MILK-1"
    assert item["lines"] == 1
    assert item["gap"] == "-10"
    assert item["short"] is True
    assert payload["gap"] == "-10"
    printed = invoke("report", "receipt-gaps-by-item")
    assert "1 items off, -10 in total" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    written = invoke("report", "receipt-gaps-by-item", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,LINES,GAP"
    assert "MILK-1,1,-10" in written.stdout
