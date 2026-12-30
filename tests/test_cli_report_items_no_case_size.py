"""The loose-items report: active items with no units per case."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke


def test_an_item_with_a_case_size_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--units-per-case", "12")
    result = invoke("report", "items-no-case-size")
    assert result.exit_code == 0
    assert "every active item has a case size" in result.stdout


def test_an_item_with_no_case_size_is_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    report = json.loads(invoke("--json", "report", "items-no-case-size").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "MILK-1"
    result = invoke("report", "items-no-case-size")
    assert "1 active items have no case size" in result.stdout


def test_a_book_with_no_item_says_every_item_has_one(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "items-no-case-size")
    assert result.exit_code == 0
    assert "every active item has a case size" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    target = tmp_path / "cases.csv"
    result = invoke("report", "items-no-case-size", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,NAME"
