"""The movements-by-month report: how much the warehouse was handled."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_month_carries_its_movements_by_kind(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "move-month").stdout)
    assert report["count"] >= 1
    row = report["months"][0]
    assert len(row["month"]) == 7
    assert row["kind"]
    assert row["moves"] >= 1


def test_the_shares_add_up_to_the_month(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "move-month").stdout)
    months = {row["month"] for row in report["months"]}
    for month in months:
        total = sum(row["share_basis_points"] for row in report["months"] if row["month"] == month)
        assert total == 10_000


def test_a_book_with_no_move_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "move-month")
    assert result.exit_code == 0
    assert "no stock has moved yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "move-month")
    assert result.exit_code == 0
    assert "SHARE %" in result.stdout
    assert "busiest" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "moves.csv"
    result = invoke("report", "move-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,KIND,MOVES,SHARE %"
