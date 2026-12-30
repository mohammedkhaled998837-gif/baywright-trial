"""The pack command: a person confirms the tote before the order leaves."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_packing_confirms_what_is_in_staging(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    result = invoke("--json", "pack", "SO-1")
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["quantity"] == "4"
    assert payload["packed_at"].endswith("+00:00")


def test_packing_reports_the_quantity_in_a_sentence(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    result = invoke("pack", "SO-1")
    assert result.exit_code == 0
    assert result.stdout.strip() == "order SO-1 packed: 4 units confirmed"


def test_an_order_that_was_not_picked_cannot_be_packed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("pack", "SO-1")
    assert result.exit_code == 1
    assert "packing needs an order that is picked" in result.stderr


def test_an_order_cannot_be_packed_twice(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    result = invoke("pack", "SO-1")
    assert result.exit_code == 1
    assert "already packed" in result.stderr


def test_shipping_refuses_an_order_nobody_packed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    result = invoke("ship", "SO-1")
    assert result.exit_code == 1
    assert "shipping needs a packed order" in result.stderr
    assert "bay pack" in result.stderr


def test_the_whole_flow_leaves_nothing_in_staging(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    staged = json.loads(invoke("--json", "stock", "on-hand", "--location", "STAGE-1").stdout)
    assert staged["count"] == 0
    order = json.loads(invoke("--json", "order", "show", "SO-1").stdout)
    assert order["order"]["status"] == "shipped"
