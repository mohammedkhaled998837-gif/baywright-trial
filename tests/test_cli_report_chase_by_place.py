"""`bay report chase-by-place`: where the waiting stock is standing."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_stock_in_the_dock_is_listed_without_a_place(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "report", "chase-by-place").stdout)
    assert payload["walk"] == 1
    place = payload["places"][0]
    assert place["place"] == "no place recorded"
    assert place["items"] == 1
    assert place["quantity"] == "10"
    printed = invoke("report", "chase-by-place")
    assert "1 places to walk, 10 waiting" in printed.stdout


def test_placed_stock_is_not_waiting(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "chase-by-place")
    assert "nothing is waiting for a shelf" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    written = invoke("report", "chase-by-place", "--csv", "-")
    assert written.stdout.splitlines()[0] == "PLACE,ITEMS,QUANTITY"
    assert "no place recorded,1,10" in written.stdout
