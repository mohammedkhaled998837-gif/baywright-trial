"""The stock-share report: what part of the units on the shelves belongs to each item."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_item_on_the_shelf_holds_all_the_units(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "stock-share").stdout)
    assert report["count"] >= 1
    row = report["items"][0]
    assert row["sku"] == "MILK-1"
    assert row["units"] >= 1
    assert row["share_basis_points"] == 10_000


def test_an_empty_shelf_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "stock-share")
    assert result.exit_code == 0
    assert "nothing is on the shelves" in result.stdout


def test_the_shares_add_up_to_the_whole(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "stock-share").stdout)
    assert sum(row["share_basis_points"] for row in report["items"]) == 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "stock-share")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the units" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "stock.csv"
    result = invoke("report", "stock-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS,SHARE %"
