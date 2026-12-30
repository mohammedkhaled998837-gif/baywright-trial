"""The no-reorder-point report: stocked items nobody set a point for."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_stocked_item_with_a_point_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "reorder", "MILK-1", "--at", "5")
    result = invoke("report", "items-no-reorder")
    assert result.exit_code == 0
    assert "every stocked item has a reorder point" in result.stdout


def test_a_stocked_item_with_no_point_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "items-no-reorder").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "MILK-1"
    result = invoke("report", "items-no-reorder")
    assert "no reorder point" in result.stdout


def test_a_book_with_nothing_says_every_item_has_one(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "items-no-reorder")
    assert result.exit_code == 0
    assert "every stocked item has a reorder point" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "points.csv"
    result = invoke("report", "items-no-reorder", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS"
