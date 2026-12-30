"""The ship command: the last step of an order."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_shipping_reports_what_left(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    result = invoke("ship", "SO-1")
    assert result.exit_code == 0
    assert result.stdout.strip() == "order SO-1 shipped: 4 units"


def test_the_warehouse_holds_less_after_a_shipment(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    held = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    assert sum(float(entry["quantity"]) for entry in held["stock"]) == 6
    staged = json.loads(invoke("--json", "stock", "on-hand", "--location", "STAGE-1").stdout)
    assert staged["count"] == 0


def test_the_order_is_shipped_afterwards(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    payload = json.loads(invoke("--json", "order", "show", "SO-1").stdout)
    assert payload["order"]["status"] == "shipped"


def test_an_order_that_was_not_picked_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("ship", "SO-1")
    assert result.exit_code == 1
    assert "shipping needs an order that is picked" in result.stderr


def test_an_unknown_order_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("ship", "SO-404")
    assert result.exit_code == 2
    assert "no order has this number" in result.stderr


def test_a_short_shipment_reports_the_gap(invoke: Invoke) -> None:
    """An order picked short ships what staging holds and says what is missing."""
    seed_open_order(invoke, ordered="12", stocked="5")
    invoke("pick", "SO-1", "--short")
    invoke("pack", "SO-1")
    refused = invoke("ship", "SO-1")
    assert refused.exit_code == 1
    result = invoke("ship", "SO-1", "--short")
    assert result.exit_code == 0
    assert result.stdout.strip() == "order SO-1 shipped short: 5 units, 7 short"
    left = json.loads(invoke("--json", "stock", "on-hand", "--location", "STAGE-1").stdout)
    assert left["count"] == 0
