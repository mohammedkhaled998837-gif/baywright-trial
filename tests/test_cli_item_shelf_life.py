"""`bay item shelf-life`: correcting how long an item keeps."""

from __future__ import annotations

import json

from tests.conftest import Invoke


def test_a_shelf_life_is_recorded(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    changed = json.loads(invoke("--json", "item", "shelf-life", "MILK-1", "--days", "21").stdout)
    assert changed["shelf_life_days"] == 21
    shown = json.loads(invoke("--json", "item", "show", "MILK-1").stdout)
    assert shown["shelf_life_days"] == 21
    printed = invoke("item", "shelf-life", "MILK-1", "--days", "21")
    assert "keeps 21 days" in printed.stdout


def test_a_shelf_life_can_be_cleared(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar", "--shelf-life-days", "300")
    cleared = json.loads(invoke("--json", "item", "shelf-life", "SOAP-1", "--clear").stdout)
    assert cleared["shelf_life_days"] is None
    result = invoke("item", "shelf-life", "SOAP-1", "--clear")
    assert "has no shelf life now" in result.stdout


def test_a_shelf_life_of_no_days_is_refused(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    result = invoke("item", "shelf-life", "MILK-1", "--days", "0")
    assert result.exit_code != 0
    assert "at least one day" in result.stderr


def test_no_flag_shows_the_life_it_holds(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "10")
    shown = json.loads(invoke("--json", "item", "shelf-life", "MILK-1").stdout)
    assert shown["shelf_life_days"] == 10
