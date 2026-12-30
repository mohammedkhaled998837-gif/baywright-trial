"""`bay report receipt-line-gaps`: each posted line against its own movement."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_matched_line_is_not_a_gap(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "receipt-line-gaps").stdout)
    assert payload["checked"] == 1
    assert payload["lines"] == []
    printed = invoke("report", "receipt-line-gaps")
    assert "every one of the 1 posted lines" in printed.stdout


def test_a_line_whose_lot_moved_nothing_is_a_gap(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    payload = json.loads(invoke("--json", "report", "receipt-line-gaps").stdout)
    gap = payload["lines"][0]
    assert gap["number"] == "DN-1"
    assert gap["line_no"] == 1
    assert gap["lot"] == "L-1"
    assert gap["claimed"] == "10"
    assert gap["moved"] == "0"
    assert gap["gap"] == "-10"
    assert payload["short"] == 1
    printed = invoke("report", "receipt-line-gaps")
    assert "1 lines off on 1 posted lines, 1 short" in printed.stdout


def test_a_line_whose_lot_moved_more_is_over(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE stock_move SET quantity_milli = 12000 WHERE reference_type = 'receipt'")
    payload = json.loads(invoke("--json", "report", "receipt-line-gaps").stdout)
    assert payload["lines"][0]["gap"] == "2"
    assert payload["short"] == 0


def test_the_gaps_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    written = invoke("report", "receipt-line-gaps", "--csv", "-")
    assert written.stdout.splitlines()[0] == "NUMBER,LINE,SKU,LOT,CLAIMED,MOVED,GAP"
    assert "DN-1" in written.stdout


def test_a_line_with_no_lot_reads_its_item_movement(invoke: Invoke) -> None:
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
    invoke("receipt", "post", "DN-2")
    payload = json.loads(invoke("--json", "report", "receipt-line-gaps").stdout)
    assert payload["checked"] == 2
    assert payload["lines"] == []


def test_a_line_whose_lot_is_gone_reads_as_unmoved(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    with database.transaction() as tx:
        tx.execute("UPDATE receipt_line SET lot_code = 'GHOST-1' WHERE line_no = 1")
    payload = json.loads(invoke("--json", "report", "receipt-line-gaps").stdout)
    assert payload["checked"] == 1
    assert payload["lines"][0]["moved"] == "0"
