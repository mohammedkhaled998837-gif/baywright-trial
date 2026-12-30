"""`bay report receipt-gaps-by-supplier`: which supplier keeps disagreeing."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_matched_receipt_leaves_no_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "receipt-gaps-by-supplier").stdout)
    assert payload["suppliers"] == []
    printed = invoke("report", "receipt-gaps-by-supplier")
    assert "no supplier disagrees with the ledger" in printed.stdout


def test_a_gap_is_attributed_to_its_supplier(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    payload = json.loads(invoke("--json", "report", "receipt-gaps-by-supplier").stdout)
    supplier = payload["suppliers"][0]
    assert supplier["code"] == "SUP-1"
    assert supplier["name"] == "Nile Dairy"
    assert supplier["lines"] == 1
    assert supplier["gap"] == "-10"
    assert supplier["short"] is True
    assert payload["gap"] == "-10"
    printed = invoke("report", "receipt-gaps-by-supplier")
    assert "1 suppliers off, -10 in total" in printed.stdout


def test_two_suppliers_are_counted_apart(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-2")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "5",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-2")
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    payload = json.loads(invoke("--json", "report", "receipt-gaps-by-supplier").stdout)
    codes = [supplier["code"] for supplier in payload["suppliers"]]
    assert codes == ["SUP-1", "SUP-2"]


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'receipt'")
    written = invoke("report", "receipt-gaps-by-supplier", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SUPPLIER,NAME,LINES,GAP"
    assert "SUP-1,Nile Dairy,1,-10" in written.stdout
