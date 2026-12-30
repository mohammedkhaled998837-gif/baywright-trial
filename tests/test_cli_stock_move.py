"""`bay stock move`: a transfer between two locations."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def _second_location(invoke: Invoke) -> None:
    """A second shelf the same stock can move to."""
    invoke(
        "location",
        "add",
        "--code",
        "B-01-01",
        "--aisle",
        "2",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
    )


def test_stock_moves_from_one_location_to_another(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_location(invoke)
    moved = json.loads(
        invoke(
            "--json",
            "stock",
            "move",
            "--item",
            "MILK-1",
            "--quantity",
            "4",
            "--from",
            "A-01-01",
            "--to",
            "B-01-01",
            "--lot",
            "L-1",
        ).stdout
    )
    assert moved["quantity"] == "4"
    assert moved["from"] == "A-01-01"
    assert moved["to"] == "B-01-01"
    printed = invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--from",
        "A-01-01",
        "--to",
        "B-01-01",
        "--lot",
        "L-1",
    )
    assert printed.exit_code == 0
    assert "moved 2 MILK-1 from A-01-01 to B-01-01" in printed.stdout


def test_the_total_does_not_change(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_location(invoke)
    invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "4",
        "--from",
        "A-01-01",
        "--to",
        "B-01-01",
        "--lot",
        "L-1",
    )
    on_hand = json.loads(invoke("--json", "stock", "on-hand").stdout)
    total = sum(float(row["quantity"]) for row in on_hand["stock"])
    assert total == 10.0


def test_more_than_the_location_holds_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_location(invoke)
    result = invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "40",
        "--from",
        "A-01-01",
        "--to",
        "B-01-01",
        "--lot",
        "L-1",
    )
    assert result.exit_code != 0
    assert "does not hold this much" in result.stderr


def test_a_move_to_the_same_place_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--from",
        "A-01-01",
        "--to",
        "A-01-01",
        "--lot",
        "L-1",
    )
    assert result.exit_code != 0
    assert "two different locations" in result.stderr
