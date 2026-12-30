"""The storage-hold report: how long the stock behind the storage money sat."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()


def test_a_month_carries_its_dwell(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "storage-hold").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == YESTERDAY[:7]
    assert float(row["units"]) > 0
    assert float(row["unit_days"]) > 0
    assert row["dwell_days"] >= 1


def test_the_dwell_is_the_unit_days_over_the_units(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "storage-hold").stdout)
    row = report["months"][0]
    assert row["dwell_days"] == round(float(row["unit_days"]) / float(row["units"]))


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "storage-hold")
    assert result.exit_code == 0
    assert "DWELL DAYS" in result.stdout
    assert "the longest dwell is" in result.stdout


def test_a_book_with_no_charge_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "storage-hold")
    assert result.exit_code == 0
    assert "no storage charge has been priced yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "hold.csv"
    result = invoke("report", "storage-hold", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,CHARGES,UNITS,UNIT-DAYS,DWELL DAYS,CHARGED"
