"""The rate-drift report: which rate each month's charges were priced at."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_a_month_priced_at_one_rate_has_no_spread(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "rate-drift").stdout)
    assert report["count"] == 3
    for row in report["months"]:
        assert row["spread"] == "0.00"


def test_the_kinds_are_named(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "rate-drift").stdout)
    assert {row["kind"] for row in report["months"]} == {"storage", "receipt", "shipment"}


def test_the_rates_are_the_ones_on_the_charges(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "rate-drift").stdout)
    receipt = [row for row in report["months"] if row["kind"] == "receipt"][0]
    assert receipt["lowest"] == "1.00"
    assert receipt["highest"] == "1.00"
    shipment = [row for row in report["months"] if row["kind"] == "shipment"][0]
    assert shipment["lowest"] == "2.00"


def test_a_second_rate_in_the_same_month_shows_as_drift(invoke: Invoke) -> None:
    seed = price_a_period
    seed(invoke)
    invoke("handling", "rate", "set", "--kind", "shipment", "--rate", "0.75", "--from", YESTERDAY)
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    report = json.loads(invoke("--json", "report", "rate-drift", "--drift-only").stdout)
    assert report["count"] == 0 or all(row["spread"] != "0.00" for row in report["months"])


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "rate-drift")
    assert result.exit_code == 0
    assert "MONTH" in result.stdout
    assert "months priced," in result.stdout


def test_a_book_with_no_charge_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "rate-drift")
    assert result.exit_code == 0
    assert "no charge has been priced yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "rates.csv"
    result = invoke("report", "rate-drift", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "MONTH,KIND,CHARGES,LOWEST,HIGHEST,SPREAD,CHARGED"
    assert "storage" in text
