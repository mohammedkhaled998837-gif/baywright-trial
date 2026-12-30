"""The lot-less-stock report: units on a shelf that belong to no lot."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_lotted_shelf_has_no_lotless_stock(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "stock-no-lot")
    assert result.exit_code == 0
    assert "every unit on the shelves belongs to a lot" in result.stdout


def test_a_book_with_nothing_says_the_same(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "stock-no-lot")
    assert result.exit_code == 0
    assert "every unit on the shelves belongs to a lot" in result.stdout


def test_the_json_shape_carries_the_count(invoke: Invoke) -> None:
    invoke("init")
    report = json.loads(invoke("--json", "report", "stock-no-lot").stdout)
    assert report["count"] == 0


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "lotless.csv"
    result = invoke("report", "stock-no-lot", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS,ROWS"
