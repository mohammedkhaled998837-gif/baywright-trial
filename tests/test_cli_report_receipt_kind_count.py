"""The receipt-kinds report: how many kinds of item each receipt carried."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_month_carries_its_receipts_and_kinds(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-kinds").stdout)
    assert report["count"] >= 1
    row = report["months"][0]
    assert len(row["month"]) == 7
    assert row["receipts"] >= 1
    assert row["kinds"] >= 1
    assert row["average_kinds"] >= 1


def test_a_book_with_no_receipt_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipt-kinds")
    assert result.exit_code == 0
    assert "no receipt has been created yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "receipt-kinds")
    assert result.exit_code == 0
    assert "AVERAGE KINDS" in result.stdout
    assert "averaged" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "kinds.csv"
    result = invoke("report", "receipt-kinds", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,RECEIPTS,KINDS,AVERAGE KINDS"
