"""`bay report item-putaway-gaps`: what arrived and never reached a shelf, by item."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_fully_placed_item_leaves_no_gap(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "item-putaway-gaps").stdout)
    assert payload["checked"] == 1
    assert payload["items"] == []
    printed = invoke("report", "item-putaway-gaps")
    assert "has reached a shelf" in printed.stdout


def test_an_unplaced_delivery_is_a_gap(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "report", "item-putaway-gaps").stdout)
    gap = payload["items"][0]
    assert gap["sku"] == "MILK-1"
    assert gap["received"] == "10"
    assert gap["placed"] == "0"
    assert gap["waiting"] == "10"
    assert payload["waiting"] == "10"
    printed = invoke("report", "item-putaway-gaps")
    assert "1 items waiting, 10 in total" in printed.stdout


def test_a_partly_placed_delivery_shows_the_rest(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE stock_move SET quantity_milli = 4000"
            " WHERE reference_type = 'putaway' AND quantity_milli > 0"
        )
    payload = json.loads(invoke("--json", "report", "item-putaway-gaps").stdout)
    assert payload["items"][0]["waiting"] == "6"


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    written = invoke("report", "item-putaway-gaps", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,RECEIVED,PLACED,WAITING"
    assert "MILK-1,10,0,10" in written.stdout
