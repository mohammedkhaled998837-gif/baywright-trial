"""`bay report chase-list`: who to ring about stock still waiting."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_placed_receipt_leaves_nothing_to_chase(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "chase-list").stdout)
    assert payload["chases"] == []
    assert payload["outstanding"] == "0"
    printed = invoke("report", "chase-list")
    assert "nothing to chase" in printed.stdout


def test_a_waiting_receipt_names_the_supplier_and_its_number(
    invoke: Invoke, database: Database
) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "report", "chase-list").stdout)
    chase = payload["chases"][0]
    assert chase["number"] == "DN-1"
    assert chase["supplier"] == "SUP-1"
    assert chase["phone"] == "01061998837"
    assert chase["outstanding"] == "10"
    assert payload["ringable"] == 1
    printed = invoke("report", "chase-list")
    assert "1 receipts to chase" in printed.stdout
    assert "01061998837" in printed.stdout


def test_a_supplier_without_a_number_is_still_counted(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "report", "chase-list").stdout)
    assert payload["chases"][0]["phone"] is None
    assert payload["ringable"] == 0
    assert payload["chases"][0]["outstanding"] == "10"


def test_two_lines_on_one_receipt_are_one_call(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--expires",
        "2027-02-01",
    )
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "3",
        "--expires",
        "2027-02-01",
    )
    invoke("receipt", "post", "DN-2")
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "report", "chase-list").stdout)
    assert len(payload["chases"]) == 2
    mine = next(chase for chase in payload["chases"] if chase["number"] == "DN-2")
    assert mine["outstanding"] == "5"


def test_the_chase_list_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    written = invoke("report", "chase-list", "--csv", "-")
    assert written.stdout.splitlines()[0] == "RECEIPT,SUPPLIER,NUMBER,AGE,OUTSTANDING"
    assert "DN-1,SUP-1" in written.stdout
