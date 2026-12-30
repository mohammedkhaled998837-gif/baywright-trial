"""The still-items report: items holding stock that have never moved."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_item_that_arrived_and_moved_is_not_still(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "still-items")
    assert result.exit_code == 0
    assert "every item holding stock has moved" in result.stdout


def test_a_book_with_nothing_says_the_same(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "still-items")
    assert result.exit_code == 0
    assert "every item holding stock has moved" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "still.csv"
    result = invoke("report", "still-items", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS,PLACES"


def test_the_json_shape_carries_the_count(invoke: Invoke) -> None:
    invoke("init")
    report = json.loads(invoke("--json", "report", "still-items").stdout)
    assert report["count"] == 0
