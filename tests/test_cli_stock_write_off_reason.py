"""A stock write-off records why, the way every other write-off does."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order
from tests.test_cli_report_calls import an_invoice


def test_a_blank_reason_is_refused(invoke: Invoke) -> None:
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
        "--reason",
        "   ",
    )
    assert result.exit_code != 0
    assert "a write-off needs a reason" in result.stderr
    on_hand = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    assert on_hand["stock"][0]["quantity"] == "10"


def test_a_real_reason_still_writes_off(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--location",
        "A-01-01",
        "--reason",
        "crate dropped",
    )
    assert result.exit_code == 0
    assert "wrote off 2 MILK-1" in result.stdout
    assert "crate dropped" in result.stdout
    on_hand = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    assert [row["quantity"] for row in on_hand["stock"]] == ["8"]


def test_the_money_write_off_keeps_its_own_refusal(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    result = invoke("invoice", "write-off", "INV-1", "--reason", "  ")
    assert result.exit_code != 0
    assert "a write-off needs a reason" in result.stderr


def test_more_than_the_place_holds_is_still_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "99",
        "--location",
        "A-01-01",
        "--reason",
        "crate dropped",
    )
    assert result.exit_code != 0
    assert "does not hold this much" in result.stderr


def test_a_zero_quantity_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "0",
        "--location",
        "A-01-01",
        "--reason",
        "crate dropped",
    )
    assert result.exit_code != 0
    assert "removes a positive quantity" in result.stderr
