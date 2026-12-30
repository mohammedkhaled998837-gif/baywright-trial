"""`bay report place-age`: the stock that has sat longest, by place."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_the_place_holding_old_stock_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "place-age", "--as-of", "2027-06-01").stdout)
    place = payload["places"][0]
    assert place["place"] == "A-01-01"
    assert place["oldest_days"] >= 90
    assert place["old_quantity"] == "10"
    assert place["quantity"] == "10"
    printed = invoke("report", "place-age", "--as-of", "2027-06-01")
    assert "1 places with stock older than 90 days" in printed.stdout


def test_fresh_stock_is_not_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "place-age", "--as-of", "2027-01-20", "--days", "90")
    assert "no place holds stock older than 90 days" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "place-age", "--as-of", "2027-06-01", "--csv", "-")
    assert written.stdout.splitlines()[0] == "PLACE,OLDEST_DAYS,OLD_QUANTITY,ON_HAND"
    assert written.stdout.splitlines()[1].startswith("A-01-01,")


def test_stock_with_no_place_is_not_a_place(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "INSERT INTO stock_move (id, occurred_at, kind, item_id, lot_id, location_id,"
            " quantity_milli, reference_type, reference_id, note, created_at, updated_at)"
            " VALUES ('sm-dock', '2027-01-16T09:00:00+00:00', 'adjustment',"
            " (SELECT id FROM item WHERE sku = 'MILK-1'), NULL, NULL, 5000, 'test', 'dock',"
            " 'on the dock', '2027-01-16T09:00:00+00:00', '2027-01-16T09:00:00+00:00')"
        )
    payload = json.loads(invoke("--json", "report", "place-age", "--as-of", "2027-06-01").stdout)
    assert [place["place"] for place in payload["places"]] == ["A-01-01"]
