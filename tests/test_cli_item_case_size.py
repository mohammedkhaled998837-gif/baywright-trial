"""`bay item case-size`: correcting how many units a case holds."""

from __future__ import annotations

import json

from tests.conftest import Invoke


def test_a_case_size_is_recorded(invoke: Invoke) -> None:
    invoke("init")
    invoke(
        "item",
        "add",
        "--sku",
        "MILK-1",
        "--name",
        "Milk 1L",
        "--uom",
        "case",
        "--units-per-case",
        "6",
    )
    changed = json.loads(invoke("--json", "item", "case-size", "MILK-1", "--units", "12").stdout)
    assert changed["units_per_case"] == 12
    shown = json.loads(invoke("--json", "item", "show", "MILK-1").stdout)
    assert shown["units_per_case"] == 12
    printed = invoke("item", "case-size", "MILK-1", "--units", "12")
    assert "holds 12 a case" in printed.stdout


def test_a_case_size_can_be_cleared(invoke: Invoke) -> None:
    invoke("init")
    invoke(
        "item",
        "add",
        "--sku",
        "MILK-1",
        "--name",
        "Milk 1L",
        "--uom",
        "case",
        "--units-per-case",
        "6",
    )
    cleared = json.loads(invoke("--json", "item", "case-size", "MILK-1", "--clear").stdout)
    assert cleared["units_per_case"] is None
    result = invoke("item", "case-size", "MILK-1", "--clear")
    assert "has no case size now" in result.stdout


def test_a_case_of_one_is_refused(invoke: Invoke) -> None:
    invoke("init")
    invoke(
        "item",
        "add",
        "--sku",
        "MILK-1",
        "--name",
        "Milk 1L",
        "--uom",
        "case",
        "--units-per-case",
        "6",
    )
    result = invoke("item", "case-size", "MILK-1", "--units", "1")
    assert result.exit_code != 0
    assert "at least two units" in result.stderr


def test_a_case_size_on_an_item_counted_in_units_is_refused(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    result = invoke("item", "case-size", "MILK-1", "--units", "12")
    assert result.exit_code != 0
    assert "counted in cases" in result.stderr


def test_no_flag_shows_the_size_it_holds(invoke: Invoke) -> None:
    invoke("init")
    invoke(
        "item",
        "add",
        "--sku",
        "MILK-1",
        "--name",
        "Milk 1L",
        "--uom",
        "case",
        "--units-per-case",
        "8",
    )
    shown = json.loads(invoke("--json", "item", "case-size", "MILK-1").stdout)
    assert shown["units_per_case"] == 8
    result = invoke("item", "case-size", "MILK-1")
    assert "holds 8 a case" in result.stdout
