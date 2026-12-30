"""`bay stock write-off`: stock taken off a shelf on purpose."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_write_off_takes_the_units_off_the_shelf(invoke: Invoke) -> None:
    seed_open_order(invoke)
    gone = json.loads(
        invoke(
            "--json",
            "stock",
            "write-off",
            "--item",
            "MILK-1",
            "--quantity",
            "3",
            "--location",
            "A-01-01",
            "--lot",
            "L-1",
            "--reason",
            "damaged in a fall",
        ).stdout
    )
    assert gone["quantity"] == "3"
    assert gone["reason"] == "damaged in a fall"
    on_hand = json.loads(invoke("--json", "stock", "on-hand").stdout)
    assert sum(float(row["quantity"]) for row in on_hand["stock"]) == 7.0
    printed = invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--location",
        "A-01-01",
        "--lot",
        "L-1",
        "--reason",
        "sample",
    )
    assert printed.exit_code == 0
    assert "wrote off 1 MILK-1 at A-01-01: sample" in printed.stdout


def test_the_ledger_records_it_as_an_adjustment(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--location",
        "A-01-01",
        "--lot",
        "L-1",
        "--reason",
        "expired",
    )
    traced = json.loads(invoke("--json", "lot", "trace", "L-1").stdout)
    assert traced["moves"][0]["kind"] == "adjustment"
    assert traced["moves"][0]["quantity"] == "-2"


def test_more_than_the_shelf_holds_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "40",
        "--location",
        "A-01-01",
        "--lot",
        "L-1",
        "--reason",
        "expired",
    )
    assert result.exit_code != 0
    assert "does not hold this much" in result.stderr


def test_a_write_off_without_a_reason_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--location",
        "A-01-01",
        "--lot",
        "L-1",
    )
    assert result.exit_code != 0
