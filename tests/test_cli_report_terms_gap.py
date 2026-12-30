"""The terms-gap report: the terms agreed against the terms the bills allowed."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill_on_terms(invoke: Invoke, *, days: int = 30) -> None:
    """A priced period, invoiced to a customer whose record says one set of terms."""
    price_a_period(invoke)
    invoke("partner", "terms", "CUS-1", "--days", str(days))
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


def test_a_customer_on_the_terms_they_were_given_is_within_a_day(invoke: Invoke) -> None:
    a_bill_on_terms(invoke, days=30)
    report = json.loads(invoke("--json", "report", "terms-gap").stdout)
    # The due day is counted from the day the bill was issued, so a bill priced the day before its
    # period ends can land one day either side of the agreed number.
    for row in report["customers"]:
        assert abs(row["gap"]) <= 1


def test_a_bill_with_no_terms_recorded_is_left_out(invoke: Invoke) -> None:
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
    report = json.loads(invoke("--json", "report", "terms-gap").stdout)
    assert report["count"] == 0


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "terms-gap")
    assert result.exit_code == 0
    assert "every bill was issued on the terms the customer was given" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    invoke("init")
    target = tmp_path / "gaps.csv"
    result = invoke("report", "terms-gap", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,AGREED,ALLOWED,GAP"
