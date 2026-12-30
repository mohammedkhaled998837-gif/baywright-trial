"""`bay report receipt-gaps`: posted receipts whose ledger misses their lines."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_matched_receipt_is_not_a_gap(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "receipt-gaps").stdout)
    assert payload["checked"] == 1
    assert payload["gaps"] == []
    printed = invoke("report", "receipt-gaps")
    assert "matches its lines" in printed.stdout


def test_a_write_off_after_posting_is_not_a_receipt_gap(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "-2",
        "--location",
        "A-01-01",
        "--reason",
        "damaged",
    )
    payload = json.loads(invoke("--json", "report", "receipt-gaps").stdout)
    assert payload["gaps"] == []
    assert payload["checked"] == 1
    assert payload["short"] == 0


def test_a_receipt_with_no_ledger_row_reads_as_a_gap(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    payload = json.loads(invoke("--json", "report", "receipt-gaps").stdout)
    assert payload["short"] == 1
    gap = payload["gaps"][0]
    assert gap["number"] == "DN-1"
    assert gap["sku"] == "MILK-1"
    assert gap["claimed"] == "10"
    assert gap["moved"] == "0"
    assert gap["gap"] == "-10"
    printed = invoke("report", "receipt-gaps")
    assert "1 gaps on 1 posted receipts, 1 short" in printed.stdout


def test_an_extra_ledger_row_reads_as_an_excess(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE stock_move SET quantity_milli = 12000 WHERE reference_type = 'receipt'")
    payload = json.loads(invoke("--json", "report", "receipt-gaps").stdout)
    assert payload["gaps"][0]["gap"] == "2"
    assert payload["short"] == 0
