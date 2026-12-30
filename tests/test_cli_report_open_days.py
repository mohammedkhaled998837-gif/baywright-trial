"""The book-age report: how long the money has been owed."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke) -> float:
    """A priced period, invoiced to one customer, with its total."""
    price_a_period(invoke)
    issued = json.loads(
        invoke(
            "--json",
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
        ).stdout
    )
    return float(issued["total"])


def test_a_bill_issued_today_is_no_days_old(invoke: Invoke) -> None:
    total = a_bill(invoke)
    report = json.loads(invoke("--json", "report", "open-days").stdout)
    assert report["bills"] == 1
    assert report["owed"] == f"{total:.2f}"
    assert report["age_days"] == 0


def test_the_age_follows_the_day_it_is_asked_on(invoke: Invoke) -> None:
    a_bill(invoke)
    later = (TODAY + timedelta(days=30)).isoformat()
    report = json.loads(invoke("--json", "report", "open-days", "--as-of", later).stdout)
    assert report["age_days"] == 30
    assert report["worst_days"] == 30


def test_a_paid_bill_has_no_age(invoke: Invoke) -> None:
    total = a_bill(invoke)
    invoke("invoice", "pay", "INV-1", "--amount", f"{total:.2f}")
    result = invoke("report", "open-days")
    assert result.exit_code == 0
    assert "no bill is open" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "open-days")
    assert result.exit_code == 0
    assert "AGE DAYS" in result.stdout
    assert "days old on average" in result.stdout


def test_the_row_writes_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "age.csv"
    result = invoke("report", "open-days", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "BILLS,OWED,AGE DAYS,WORST DAYS"
