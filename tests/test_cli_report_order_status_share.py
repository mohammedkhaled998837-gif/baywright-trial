"""The order-status report: what part of the order book is in each state."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_book_carries_its_states(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "order-status-share").stdout)
    assert report["count"] >= 1
    row = report["states"][0]
    assert row["status"]
    assert row["orders"] >= 1


def test_the_shares_add_up_to_the_whole(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "order-status-share").stdout)
    assert sum(row["share_basis_points"] for row in report["states"]) == 10_000


def test_a_book_with_no_order_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "order-status-share")
    assert result.exit_code == 0
    assert "no order has been created yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "order-status-share")
    assert result.exit_code == 0
    assert "STATUS" in result.stdout
    assert "most of the book is" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "states.csv"
    result = invoke("report", "order-status-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "STATUS,ORDERS,SHARE %"
