"""The storage-days report: how many unit-days the storage money bought."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()


def test_a_month_carries_its_unit_days_and_money(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "storage-days").stdout)
    assert report["count"] == 1
    row = report["months"][0]
    assert row["month"] == YESTERDAY[:7]
    assert float(row["unit_days"]) > 0
    assert float(row["charged"]) > 0


def test_the_yield_is_the_money_per_thousand_unit_days(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "storage-days").stdout)
    row = report["months"][0]
    days = round(float(row["unit_days"]) * 1000)
    charged = round(float(row["charged"]) * 100)
    assert round(float(row["per_thousand"]) * 100) == round(charged * 1000 * 1000 / days)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "storage-days")
    assert result.exit_code == 0
    assert "UNIT-DAYS" in result.stdout
    assert "unit-days worth" in result.stdout


def test_a_book_with_no_storage_charge_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "storage-days")
    assert result.exit_code == 0
    assert "no storage charge has been priced yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "days.csv"
    result = invoke("report", "storage-days", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,CHARGES,UNIT-DAYS,CHARGED,PER 1000"
