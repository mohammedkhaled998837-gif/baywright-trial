"""The order-kinds report: how many kinds of item each order asked for."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_month_carries_its_orders_and_kinds(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "order-kinds").stdout)
    assert report["count"] >= 1
    row = report["months"][0]
    assert row["orders"] >= 1
    assert row["kinds"] >= 1
    assert row["average_kinds"] >= 1


def test_a_book_with_no_order_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "order-kinds")
    assert result.exit_code == 0
    assert "no order has been created yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "order-kinds")
    assert result.exit_code == 0
    assert "AVERAGE KINDS" in result.stdout
    assert "averaged" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "kinds.csv"
    result = invoke("report", "order-kinds", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,ORDERS,KINDS,AVERAGE KINDS"
