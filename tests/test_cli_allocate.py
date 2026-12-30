"""The allocate command: the proposal an order would be picked from."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_allocate_prints_the_picks_it_would_make(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("allocate", "SO-1")
    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if not line.startswith("-")]
    assert lines[0].split() == ["LINE", "ITEM", "LOT", "LOCATION", "QUANTITY"]
    assert lines[1].split() == ["1", "MILK-1", "L-1", "A-01-01", "4"]


def test_allocate_moves_nothing(invoke: Invoke) -> None:
    seed_open_order(invoke)
    before = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    invoke("allocate", "SO-1")
    after = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    assert before == after


def test_a_shortage_is_reported_and_answered_negatively(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="50")
    result = invoke("allocate", "SO-1")
    assert result.exit_code == 1
    assert "short 40 units" in result.stdout


def test_json_carries_the_plan_and_the_shortage(invoke: Invoke) -> None:
    seed_open_order(invoke, ordered="50")
    payload = json.loads(invoke("--json", "allocate", "SO-1").stdout)
    assert payload["covered"] is False
    assert payload["shortage"] == "40"
    assert payload["strategy"] == "fefo"
    assert payload["picks"][0]["quantity"] == "10"


def test_an_unknown_order_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("allocate", "SO-404")
    assert result.exit_code == 2
    assert "no order has this number" in result.stderr


def test_the_strategy_can_be_chosen(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "allocate", "SO-1", "--strategy", "fifo").stdout)
    assert payload["strategy"] == "fifo"
