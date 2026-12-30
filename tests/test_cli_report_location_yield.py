"""The location-yield report: what each shelf earned in storage money."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()


def test_the_charged_location_is_one_row(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "location-yield").stdout)
    assert report["count"] == 1
    row = report["locations"][0]
    assert row["location"] == "A-01-01"
    assert row["kind"] in {"pick", "reserve"}
    assert float(row["charged"]) > 0
    assert float(row["unit_days"]) > 0


def test_the_yield_is_the_money_per_thousand_unit_days(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "location-yield").stdout)
    row = report["locations"][0]
    days = round(float(row["unit_days"]) * 1000)
    charged = round(float(row["charged"]) * 100)
    assert round(float(row["per_thousand"]) * 100) == round(charged * 1000 * 1000 / days)


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "location-yield")
    assert result.exit_code == 0
    assert "LOCATION" in result.stdout
    assert "the best earner is A-01-01" in result.stdout


def test_a_book_with_no_charge_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "location-yield")
    assert result.exit_code == 0
    assert "no storage charge has been priced yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "yield.csv"
    result = invoke("report", "location-yield", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "LOCATION,KIND,CHARGES,UNIT-DAYS,CHARGED,PER 1000"
    assert "A-01-01" in text
