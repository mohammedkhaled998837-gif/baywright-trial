"""The double-billed report: bills that cover the same days for the same customer.

The overlap is arithmetic over two periods, so the rows are built here rather than by billing the
same days twice through the CLI: the command that issues a bill refuses a period already billed,
which is the guard this page exists to find a way around.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import double_billed, invoicing
from tests.conftest import Invoke


def a_pair(*, overlap: int = 5, money: int = 2000) -> double_billed.DoubleBill:
    """One pair of bills as the page would read it."""
    return double_billed.DoubleBill(
        customer="CUS-1",
        first="INV-1",
        second="INV-2",
        first_period="2026-03-01..2026-03-31",
        second_period="2026-03-20..2026-04-19",
        overlap_days=overlap,
        money=Money(money),
    )


def test_two_bills_that_share_a_day_are_a_pair(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:
    invoke("init")
    monkeypatch.setattr(double_billed, "overlapping", lambda _tx: [a_pair()])
    report = json.loads(invoke("--json", "report", "double-billed").stdout)
    assert report["count"] == 1
    row = report["pairs"][0]
    assert row["customer"] == "CUS-1"
    assert row["first"] == "INV-1"
    assert row["second"] == "INV-2"
    assert row["overlap_days"] == 5
    assert row["money"] == "20.00"


def test_the_page_reads_the_sentence_and_the_table(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:
    invoke("init")
    monkeypatch.setattr(double_billed, "overlapping", lambda _tx: [a_pair()])
    result = invoke("report", "double-billed")
    assert result.exit_code == 0
    assert "FIRST PERIOD" in result.stdout
    assert "for 5 of the same days" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    invoke("init")
    monkeypatch.setattr(double_billed, "overlapping", lambda _tx: [a_pair()])
    target = tmp_path / "pairs.csv"
    result = invoke("report", "double-billed", "--csv", str(target))
    assert result.exit_code == 0
    header = target.read_text().splitlines()[0]
    assert header == "CUSTOMER,FIRST,SECOND,FIRST PERIOD,SECOND PERIOD,DAYS,MONEY"


def test_a_book_where_nobody_is_billed_twice_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "double-billed")
    assert result.exit_code == 0
    assert "no customer has been billed twice for the same days" in result.stdout


def test_two_periods_that_touch_on_one_day_overlap() -> None:
    assert (
        double_billed._overlap(
            date(2026, 3, 1), date(2026, 3, 31), date(2026, 3, 31), date(2026, 4, 30)
        )
        == 1
    )


def test_two_periods_that_do_not_meet_do_not_overlap() -> None:
    assert (
        double_billed._overlap(
            date(2026, 3, 1), date(2026, 3, 31), date(2026, 4, 1), date(2026, 4, 30)
        )
        == 0
    )


def test_a_voided_bill_is_not_a_double_bill(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    voided = SimpleNamespace(
        number="INV-1",
        customer_code="CUS-1",
        customer_id="CUS-1",
        voided_at="2026-04-02T09:00:00+00:00",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
        total=Money(2000),
    )
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [voided])
    assert double_billed.overlapping(transaction) == []
