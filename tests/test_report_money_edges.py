"""The empty and zero sides of the money pages added with the charge reports."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from baywright.money import Money
from baywright.store import bill_check, charge_mix
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_a_mix_with_nothing_on_it_has_no_share() -> None:
    row = charge_mix.ChargeMix(
        key="CUS-1",
        storage=Money(0),
        handling=Money(0),
        other=Money(0),
        storage_lines=0,
        handling_lines=0,
        other_lines=0,
    )
    assert row.work_share == 0
    assert row.total.cents == 0


def test_a_bill_that_matches_says_it_adds_up() -> None:
    bill = bill_check.BillCheck(
        number="INV-1",
        customer="CUS-1",
        lines=2,
        lines_total=Money(1000),
        subtotal=Money(1000),
        tax=Money(140),
        total=Money(1140),
        tax_basis_points=1400,
    )
    assert not bill.disagrees
    assert bill.reasons == "adds up"


def test_a_bill_with_no_lines_is_named_as_such() -> None:
    bill = bill_check.BillCheck(
        number="INV-1",
        customer="CUS-1",
        lines=0,
        lines_total=Money(0),
        subtotal=Money(0),
        tax=Money(0),
        total=Money(0),
        tax_basis_points=1400,
    )
    assert bill.disagrees
    assert bill.reasons == "no lines"


def test_the_month_pages_say_so_when_nothing_is_billed(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "charge-mix", "--by-month")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout
    report = json.loads(invoke("--json", "report", "charge-mix", "--by-month").stdout)
    assert report["count"] == 0


def test_the_month_page_counts_the_months_it_billed(invoke: Invoke) -> None:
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
    result = invoke("report", "charge-mix", "--by-month")
    assert result.exit_code == 0
    assert "1 months billed" in result.stdout


def test_the_period_page_says_so_when_nothing_is_waiting(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "unbilled", "--by-period")
    assert result.exit_code == 0
    assert "every priced charge is on a bill" in result.stdout


def test_the_period_page_counts_what_is_waiting(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "unbilled", "--by-period")
    assert result.exit_code == 0
    assert "periods have charges with no bill, worth" in result.stdout


def test_the_check_page_says_so_when_there_are_no_bills(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "bill-check", "--all")
    assert result.exit_code == 0
    assert "every bill adds up to its own lines" in result.stdout
    report = json.loads(invoke("--json", "report", "bill-check", "--all").stdout)
    assert report["count"] == 0
