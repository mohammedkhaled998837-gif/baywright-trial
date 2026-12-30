"""The receipt-by-month report: how many receipts arrived each month."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_month_of_the_receipt_carries_it(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-month").stdout)
    assert report["count"] >= 1
    row = report["months"][0]
    assert len(row["month"]) == 7
    assert row["receipts"] >= 1
    assert row["posted"] <= row["receipts"]


def test_a_book_with_no_receipt_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipt-month")
    assert result.exit_code == 0
    assert "no receipt has been created yet" in result.stdout


def test_the_share_of_posted_receipts_is_a_percentage(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-month").stdout)
    for row in report["months"]:
        assert 0 <= row["posted_share_basis_points"] <= 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "receipt-month")
    assert result.exit_code == 0
    assert "POSTED %" in result.stdout
    assert "posted" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "receipts.csv"
    result = invoke("report", "receipt-month", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,RECEIPTS,POSTED,POSTED %"
