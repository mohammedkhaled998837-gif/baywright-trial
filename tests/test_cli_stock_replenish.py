"""`bay stock replenish`: how much of one item comes forward."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_an_item_that_needs_nothing_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("stock", "replenish", "MILK-1")
    assert "needs nothing forward" in printed.stdout


def test_an_item_with_stock_in_bulk_says_how_much_to_move(
    invoke: Invoke, database: Database
) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "stock", "replenish", "MILK-1").stdout)
    assert payload["sku"] == "MILK-1"
    assert payload["demand"] == "4"
    assert payload["pickable"] == "0"
    assert payload["move"] == "4"
    assert payload["covered"] is True
    printed = invoke("stock", "replenish", "MILK-1")
    assert "move 4 of MILK-1 forward" in printed.stdout
    assert "bulk covers it" in printed.stdout


def test_an_item_with_no_bulk_says_it_cannot_be_covered(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'staging' WHERE code = 'A-01-01'")
    printed = invoke("stock", "replenish", "MILK-1")
    assert "bulk cannot cover it" in printed.stdout


def test_an_unknown_item_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("stock", "replenish", "NOPE-1")
    assert result.exit_code != 0
