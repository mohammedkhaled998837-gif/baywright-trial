"""The shared-name report: two SKUs answering to one name."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke


def test_two_items_with_one_name_are_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("item", "add", "--sku", "MILK-2", "--name", " milk 1l ")
    report = json.loads(invoke("--json", "report", "items-duplicate-names").stdout)
    assert report["count"] == 1
    assert report["names"][0]["skus"] == ["MILK-1", "MILK-2"]
    result = invoke("report", "items-duplicate-names")
    assert "1 names are shared by more than one item" in result.stdout


def test_items_with_their_own_names_are_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    result = invoke("report", "items-duplicate-names")
    assert result.exit_code == 0
    assert "every item answers to its own name" in result.stdout


def test_a_blocked_twin_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("item", "add", "--sku", "MILK-2", "--name", "Milk 1L")
    invoke("item", "set-status", "MILK-2", "blocked")
    result = invoke("report", "items-duplicate-names")
    assert "every item answers to its own name" in result.stdout


def test_a_book_with_no_item_says_every_name_is_its_own(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "items-duplicate-names")
    assert result.exit_code == 0
    assert "every item answers to its own name" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("item", "add", "--sku", "MILK-2", "--name", "Milk 1L")
    target = tmp_path / "names.csv"
    result = invoke("report", "items-duplicate-names", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "NAME,SKUS"
