"""The wave command: several orders, one walk, in aisle order."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def seed_second_order(invoke: Invoke, *, quantity: str = "3") -> None:
    """A second open order for the same item, so a wave has two orders to merge."""
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", quantity)
    invoke("order", "open", "SO-2")


def test_a_wave_merges_two_orders_into_one_stop(invoke: Invoke) -> None:
    seed_open_order(invoke)
    seed_second_order(invoke)
    planned = json.loads(
        invoke("--json", "wave", "plan", "--order", "SO-1", "--order", "SO-2").stdout
    )
    assert planned["count"] == 1
    stop = planned["stops"][0]
    assert stop["quantity"] == "7"
    assert stop["orders"] == ["SO-1", "SO-2"]
    assert planned["covered"] is True


def test_a_wave_says_what_it_cannot_cover(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="4", stocked="10")
    seed_second_order(invoke, quantity="93")
    planned = json.loads(
        invoke("--json", "wave", "plan", "--order", "SO-1", "--order", "SO-2").stdout
    )
    assert planned["covered"] is False
    assert planned["shortage"] == "87"


def test_a_wave_refuses_an_order_that_is_not_open(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "cancel", "SO-1")
    result = invoke("wave", "plan", "--order", "SO-1")
    assert result.exit_code == 1
    assert "open" in result.stderr


def test_a_wave_reports_the_shortfall_it_cannot_cover(invoke: Invoke) -> None:
    """A walk that cannot fill the order says how much is missing, not only that it is."""
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Shop", "--role", "customer")
    invoke(
        "location",
        "add",
        "--code",
        "A-01-01",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
    )
    invoke("order", "add", "--number", "SO-1", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-1", "--item", "MILK-1", "--quantity", "4")
    invoke("order", "open", "SO-1")
    result = invoke("wave", "plan", "--order", "SO-1")
    assert result.exit_code == 0
    # The shelf holds nothing, so there is no stop to walk - but the order is
    # short by four, and saying only "nothing to pick" would hide that.
    assert "short by 4" in result.stdout
