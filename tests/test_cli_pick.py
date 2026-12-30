"""The pick command: an open order becomes stock in staging."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_pick_reports_what_it_moved_and_where(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("pick", "SO-1")
    assert result.exit_code == 0
    assert result.stdout.strip() == "order SO-1 picked: 4 units into STAGE-1"


def test_the_stock_moves_to_staging_and_the_total_holds(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    staged = json.loads(invoke("--json", "stock", "on-hand", "--location", "STAGE-1").stdout)
    assert staged["stock"][0]["quantity"] == "4"
    shelf = json.loads(invoke("--json", "stock", "on-hand", "--location", "A-01-01").stdout)
    assert shelf["stock"][0]["quantity"] == "6"


def test_the_order_is_picked_afterwards(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    payload = json.loads(invoke("--json", "order", "show", "SO-1").stdout)
    assert payload["order"]["status"] == "picked"


def test_a_short_order_is_refused_and_nothing_moves(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="50")
    result = invoke("pick", "SO-1")
    assert result.exit_code == 1
    assert "cannot cover this order" in result.stderr
    staged = json.loads(invoke("--json", "stock", "on-hand", "--location", "STAGE-1").stdout)
    assert staged["count"] == 0


def test_picking_twice_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    result = invoke("pick", "SO-1")
    assert result.exit_code == 1
    assert "picking needs an order that is open" in result.stderr


def test_an_unknown_order_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("pick", "SO-404")
    assert result.exit_code == 2
    assert "no order has this number" in result.stderr


def test_a_short_pick_moves_what_the_shelf_has_and_says_what_is_missing(
    invoke: Invoke,
) -> None:
    """--short is the operator accepting a partial pick, and it is reported."""
    seed_open_order(invoke, ordered="12", stocked="5")
    refused = invoke("pick", "SO-1")
    assert refused.exit_code == 1
    result = invoke("pick", "SO-1", "--short")
    assert result.exit_code == 0
    assert result.stdout.strip() == "order SO-1 picked short: 5 units into STAGE-1, 7 short"
    staged = json.loads(invoke("--json", "stock", "on-hand", "--location", "STAGE-1").stdout)
    assert staged["stock"][0]["quantity"] == "5"
