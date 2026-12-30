"""The location-share report: what part of the units sits in each location."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_shelf_holding_the_stock_holds_the_share(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "location-share").stdout)
    assert report["count"] >= 1
    row = report["locations"][0]
    assert row["units"] >= 1
    assert row["share_basis_points"] == 10_000


def test_an_empty_warehouse_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "location-share")
    assert result.exit_code == 0
    assert "nothing is on the shelves" in result.stdout


def test_the_shares_add_up_to_the_whole(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "location-share").stdout)
    assert sum(row["share_basis_points"] for row in report["locations"]) == 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "location-share")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the units" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "places.csv"
    result = invoke("report", "location-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOCATION,UNITS,SHARE %"
