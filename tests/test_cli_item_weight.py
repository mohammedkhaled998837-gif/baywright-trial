"""`bay item weight`: correcting what an item weighs."""

from __future__ import annotations

import json

from tests.conftest import Invoke


def test_a_weight_is_recorded(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    changed = json.loads(invoke("--json", "item", "weight", "MILK-1", "--grams", "1050").stdout)
    assert changed["sku"] == "MILK-1"
    assert changed["weight_grams"] == 1050
    shown = json.loads(invoke("--json", "item", "show", "MILK-1").stdout)
    assert shown["weight_grams"] == 1050
    printed = invoke("item", "weight", "MILK-1", "--grams", "1050")
    assert "weighs 1050 g a unit" in printed.stdout


def test_a_weight_can_be_cleared(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--weight-g", "900")
    cleared = json.loads(invoke("--json", "item", "weight", "MILK-1", "--clear").stdout)
    assert cleared["weight_grams"] is None
    result = invoke("item", "weight", "MILK-1", "--clear")
    assert "has no weight now" in result.stdout


def test_a_weight_of_nothing_is_refused(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    result = invoke("item", "weight", "MILK-1", "--grams", "0")
    assert result.exit_code != 0
    assert "positive number of grams" in result.stderr


def test_giving_both_flags_is_refused(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    result = invoke("item", "weight", "MILK-1", "--grams", "100", "--clear")
    assert result.exit_code != 0
