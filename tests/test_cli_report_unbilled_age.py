"""The unbilled-age report: how long priced work has waited for a bill."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_a_charge_is_aged_from_the_day_its_period_ended(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "unbilled-age").stdout)
    assert report["count"] >= 2
    assert report["as_of"] == TODAY.isoformat()
    for row in report["charges"]:
        assert row["period_end"] == TOMORROW
        assert row["days"] == 0


def test_the_age_follows_the_day_it_is_asked_on(invoke: Invoke) -> None:
    price_a_period(invoke)
    later = (TODAY + timedelta(days=45)).isoformat()
    report = json.loads(invoke("--json", "report", "unbilled-age", "--as-of", later).stdout)
    for row in report["charges"]:
        assert row["days"] == 44


def test_the_bands_are_the_fixed_ones(invoke: Invoke) -> None:
    price_a_period(invoke)
    later = (TODAY + timedelta(days=45)).isoformat()
    report = json.loads(
        invoke("--json", "report", "unbilled-age", "--by-band", "--as-of", later).stdout
    )
    assert [row["band"] for row in report["bands"]] == ["31-60"]
    assert report["bands"][0]["charges"] >= 2


def test_a_bill_takes_the_charge_off_the_page(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )
    result = invoke("report", "unbilled-age")
    assert result.exit_code == 0
    assert "every priced charge is on a bill" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "unbilled-age")
    assert result.exit_code == 0
    assert "CHARGE" in result.stdout
    assert "charges waiting, the oldest" in result.stdout


def test_the_band_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "unbilled-age", "--by-band")
    assert result.exit_code == 0
    assert "BAND" in result.stdout
    assert "waiting for a bill" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "age.csv"
    result = invoke("report", "unbilled-age", "--by-band", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "BAND,CHARGES,AMOUNT"
    assert "0-30" in text
