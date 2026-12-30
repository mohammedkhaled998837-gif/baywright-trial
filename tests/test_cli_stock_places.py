"""`bay stock places`: where one item's stock sits."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_the_shelf_is_named_with_its_quantity(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "stock", "places", "MILK-1").stdout)
    assert payload["sku"] == "MILK-1"
    assert payload["spread"] == 1
    assert payload["places"][0]["code"] == "A-01-01"
    assert payload["places"][0]["quantity"] == "10"
    assert payload["places"][0]["lots"] == 1
    assert payload["pickable"] == "10"
    printed = invoke("stock", "places", "MILK-1")
    assert "A-01-01" in printed.stdout
    assert "holds 10 in 1 places, 10 pickable" in printed.stdout


def test_an_item_in_no_place_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "BOLT-1", "--name", "Bolt")
    printed = invoke("stock", "places", "BOLT-1")
    assert "BOLT-1 is in no place" in printed.stdout


def test_an_unknown_item_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("stock", "places", "NOPE-1")
    assert result.exit_code != 0


def test_stock_in_staging_is_not_pickable(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'staging' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "stock", "places", "MILK-1").stdout)
    assert payload["quantity"] == "10"
    assert payload["pickable"] == "0"
