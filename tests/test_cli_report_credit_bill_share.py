"""The credited-bills report: what part of the bills were given a credit."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke) -> None:
    """A priced period, invoiced to one customer."""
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


def test_a_credited_bill_is_part_of_the_book(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "5.00", "--reason", "goodwill")
    report = json.loads(invoke("--json", "report", "credit-bill-share").stdout)
    assert report["bills"] == 1
    assert report["credited"] == 1
    assert report["notes"] == 1
    assert report["given_back"] == "5.00"
    assert report["share_basis_points"] == 10_000


def test_a_bill_with_no_credit_is_counted_and_not_credited(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "credit-bill-share").stdout)
    assert report["bills"] == 1
    assert report["credited"] == 0
    assert report["share_basis_points"] == 0


def test_a_book_with_no_bill_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "credit-bill-share")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "credit", "INV-1", "--amount", "5.00", "--reason", "goodwill")
    result = invoke("report", "credit-bill-share")
    assert result.exit_code == 0
    assert "GIVEN BACK" in result.stdout
    assert "of the book" in result.stdout
