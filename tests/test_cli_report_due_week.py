"""The due-week report: what is due in the next week and what is already late."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_dated_bill(invoke: Invoke, *, terms: int = 30) -> float:
    """A priced period invoiced on terms, with its total."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", str(terms))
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


def test_a_bill_due_in_thirty_days_is_in_the_later_band(invoke: Invoke) -> None:
    a_dated_bill(invoke, terms=30)
    report = json.loads(invoke("--json", "report", "due-week").stdout)
    labels = [band["when"] for band in report["bands"]]
    assert "8 to 30 days" in labels or "later" in labels
    assert report["next_seven_days"] == "0.00"


def test_a_bill_due_in_a_week_is_in_the_week(invoke: Invoke) -> None:
    total = a_dated_bill(invoke, terms=7)
    report = json.loads(invoke("--json", "report", "due-week").stdout)
    assert report["next_seven_days"] == f"{total:.2f}"


def test_a_bill_past_its_day_is_late(invoke: Invoke) -> None:
    a_dated_bill(invoke, terms=7)
    later = (TODAY + timedelta(days=20)).isoformat()
    report = json.loads(invoke("--json", "report", "due-week", "--as-of", later).stdout)
    assert report["bands"][0]["when"] == "late"


def test_a_bill_with_no_due_day_is_left_out(invoke: Invoke) -> None:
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
    result = invoke("report", "due-week")
    assert result.exit_code == 0
    assert "no dated bill is open" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_dated_bill(invoke, terms=7)
    result = invoke("report", "due-week")
    assert result.exit_code == 0
    assert "WHEN" in result.stdout
    assert "due inside the next seven days" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_dated_bill(invoke, terms=7)
    target = tmp_path / "due.csv"
    result = invoke("report", "due-week", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "WHEN,BILLS,OWED"
