"""The expiry-by-month report: how many units go off in each month."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_stock_on_the_shelf_carries_an_expiry_month(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "expiry-month").stdout)
    assert report["count"] >= 1
    row = report["months"][0]
    assert len(row["month"]) == 7
    assert row["lots"] >= 1
    assert row["units"] >= 1
    assert 0 < row["share_basis_points"] <= 10_000


def test_a_book_with_nothing_dated_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "expiry-month")
    assert result.exit_code == 0
    assert "nothing on the shelves carries an expiry day" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "expiry-month")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "of the stock" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "expiry.csv"
    result = invoke("report", "expiry-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,LOTS,UNITS,SHARE %"
