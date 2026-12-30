"""The order-lines report: how many lines each order carried."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_month_carries_its_orders_and_lines(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "order-lines").stdout)
    assert report["count"] >= 1
    row = report["months"][0]
    assert len(row["month"]) == 7
    assert row["orders"] >= 1
    assert row["lines"] >= 1
    assert row["average_lines"] >= 1


def test_a_book_with_no_order_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "order-lines")
    assert result.exit_code == 0
    assert "no order has been created yet" in result.stdout


def test_the_average_never_exceeds_the_lines(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "order-lines").stdout)
    for row in report["months"]:
        assert row["average_lines"] <= max(row["lines"], 1)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "order-lines")
    assert result.exit_code == 0
    assert "AVERAGE LINES" in result.stdout
    assert "averaged" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "orders.csv"
    result = invoke("report", "order-lines", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,ORDERS,LINES,AVERAGE LINES"
