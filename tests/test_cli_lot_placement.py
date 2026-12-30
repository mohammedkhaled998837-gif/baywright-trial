"""`bay lot placement`: where one lot's stock sits, and what never reached a shelf."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_placed_lot_shows_its_shelf(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "lot", "placement", "L-1").stdout)
    assert payload["lot"] == "L-1"
    assert payload["sku"] == "MILK-1"
    assert payload["here"] == "10"
    assert payload["placed"] == "10"
    assert payload["awaiting"] == "0"
    assert payload["shelves"] == ["A-01-01"]
    printed = invoke("lot", "placement", "L-1")
    assert "A-01-01" in printed.stdout
    assert "holds 10, placed 10, awaiting 0" in printed.stdout


def test_a_lot_left_in_receiving_says_how_much_is_waiting(
    invoke: Invoke, database: Database
) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "lot", "placement", "L-1").stdout)
    assert payload["placed"] == "0"
    assert payload["awaiting"] == "10"
    assert payload["shelves"] == []


def test_a_lot_with_no_stock_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-9", "--expires", "2027-02-01")
    printed = invoke("lot", "placement", "L-9")
    assert "this lot holds no stock anywhere" in printed.stdout


def test_an_unknown_lot_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "placement", "L-404")
    assert result.exit_code != 0
