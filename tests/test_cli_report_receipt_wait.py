"""The receipt-wait report: how long stock waited before it was booked in."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_month_carries_its_receipts_and_their_wait(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-wait").stdout)
    assert report["count"] >= 1
    row = report["months"][0]
    assert len(row["month"]) == 7
    assert row["posted"] + row["waiting"] >= 1
    assert row["average_days"] >= 0
    assert row["longest"] >= 0


def test_a_book_with_no_receipt_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipt-wait")
    assert result.exit_code == 0
    assert "no receipt has been created yet" in result.stdout


def test_the_wait_is_never_negative(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-wait").stdout)
    for row in report["months"]:
        assert row["average_days"] >= 0
        assert row["longest"] >= 0


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "receipt-wait")
    assert result.exit_code == 0
    assert "AVERAGE DAYS" in result.stdout
    assert "days on average" in result.stdout or "nothing has been posted" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "waits.csv"
    result = invoke("report", "receipt-wait", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "MONTH,POSTED,WAITING,AVERAGE DAYS,LONGEST"
