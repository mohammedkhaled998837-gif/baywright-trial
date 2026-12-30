"""`bay report place-supplier-share`: whose stock stands in each place."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_the_supplier_behind_the_place_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "place-supplier-share").stdout)
    place = payload["places"][0]
    assert place["place"] == "A-01-01"
    assert place["supplier"] == "SUP-1"
    assert place["lots"] == 1
    assert place["total"] == 1
    assert place["share"] == 100
    assert payload["mixed"] == 0
    printed = invoke("report", "place-supplier-share")
    assert "1 places, 0 holding more than one supplier" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "place-supplier-share", "--csv", "-")
    assert written.stdout.splitlines()[0] == "PLACE,SUPPLIER,LOTS,TOTAL,SHARE"
    assert written.stdout.splitlines()[1] == "A-01-01,SUP-1,1,1,100%"


def test_two_suppliers_on_one_shelf_read_as_mixed(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Dairy", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-2")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "4",
        "--lot",
        "L-2",
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "post", "DN-2")
    with database.transaction() as tx:
        tx.execute(
            "UPDATE lot SET supplier_id = (SELECT id FROM partner WHERE code = 'SUP-2')"
            " WHERE code = 'L-2'"
        )
        tx.execute(
            "INSERT INTO stock_move (id, occurred_at, kind, item_id, lot_id, location_id,"
            " quantity_milli, reference_type, reference_id, note, created_at, updated_at)"
            " VALUES ('sm-second', '2027-01-17T09:00:00+00:00', 'putaway',"
            " (SELECT id FROM item WHERE sku = 'MILK-1'), (SELECT id FROM lot WHERE code = 'L-2'),"
            " (SELECT id FROM location WHERE code = 'A-01-01'), 4000, 'putaway', 'A-01-01',"
            " 'second supplier on the same shelf', '2027-01-17T09:00:00+00:00',"
            " '2027-01-17T09:00:00+00:00')"
        )
    payload = json.loads(invoke("--json", "report", "place-supplier-share").stdout)
    place = payload["places"][0]
    assert place["place"] == "A-01-01"
    assert place["total"] == 2
    assert place["share"] == 50
    assert payload["mixed"] == 1


def test_no_stock_at_all_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "place-supplier-share")
    assert "no place holds a lot from a supplier" in printed.stdout


def test_a_lot_with_no_supplier_is_not_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-3", "--expires", "2027-06-01")
    invoke("receipt", "add", "--number", "DN-3", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-3", "--item", "MILK-1", "--quantity", "2", "--lot", "L-3")
    invoke("receipt", "post", "DN-3")
    invoke("lot", "supplier", "L-3", "--clear")
    payload = json.loads(invoke("--json", "report", "place-supplier-share").stdout)
    assert payload["places"][0]["place"] == "A-01-01"
