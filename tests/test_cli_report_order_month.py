"""The order-by-month report: how many orders arrived each month."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_month_of_the_order_carries_it(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "order-month").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert len(row["month"]) == 7
    assert row["orders"] == 1
    assert row["top_count"] == 1
    assert row["top_share_basis_points"] == 10_000


def test_the_most_common_state_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "order-month").stdout)
    assert report["months"][0]["top_status"]


def test_a_book_with_no_order_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "order-month")
    assert result.exit_code == 0
    assert "no order has been created yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "order-month")
    assert result.exit_code == 0
    assert "MOST COMMON" in result.stdout
    assert "took 1 orders" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "orders.csv"
    result = invoke("report", "order-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,ORDERS,MOST COMMON,COUNT,SHARE %"
