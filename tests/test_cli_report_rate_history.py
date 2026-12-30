"""The rate-history report: every rate set, and whether it priced anything."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period


def test_a_rate_that_priced_charges_shows_them(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "rate-history").stdout)
    assert report["count"] >= 3
    used = [row for row in report["rates"] if row["charges"] > 0]
    assert used


def test_a_rate_nobody_priced_anything_at_is_named(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke("billing", "rate", "set", "--kind", "bulk", "--rate", "9.00", "--from", "2026-12-01")
    report = json.loads(invoke("--json", "report", "rate-history", "--unused").stdout)
    assert report["count"] >= 1
    assert all(row["charges"] == 0 for row in report["rates"])


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "rate-history")
    assert result.exit_code == 0
    assert "RATE FOR" in result.stdout
    assert "never priced anything" in result.stdout


def test_a_book_with_no_rate_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "rate-history")
    assert result.exit_code == 0
    assert "no rate has been set yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "rates.csv"
    result = invoke("report", "rate-history", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "KIND,RATE FOR,RATE,FROM,CHARGES"
