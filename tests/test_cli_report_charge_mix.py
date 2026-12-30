"""The charge-mix report: how a bill divides between the shelf and the work."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def bill_a_period(invoke: Invoke, *, number: str = "INV-1", customer: str = "CUS-1") -> None:
    """A priced period, invoiced to one customer."""
    price_a_period(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        number,
        "--customer",
        customer,
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )


def test_the_two_halves_add_up_to_the_bill(invoke: Invoke) -> None:
    bill_a_period(invoke)
    report = json.loads(invoke("--json", "report", "charge-mix").stdout)
    assert report["count"] == 1
    row = report["customers"][0]
    assert row["customer"] == "CUS-1"
    rent = round(float(row["storage"]) * 100)
    work = round(float(row["handling"]) * 100)
    assert rent > 0
    assert work > 0
    assert round(float(row["total"]) * 100) == rent + work


def test_the_share_is_the_work_against_the_whole(invoke: Invoke) -> None:
    bill_a_period(invoke)
    report = json.loads(invoke("--json", "report", "charge-mix").stdout)
    row = report["customers"][0]
    work = round(float(row["handling"]) * 100)
    total = round(float(row["total"]) * 100)
    assert row["work_share_basis_points"] == round(work * 10_000 / total)


def test_the_lines_are_counted_by_the_kind_behind_them(invoke: Invoke) -> None:
    bill_a_period(invoke)
    report = json.loads(invoke("--json", "report", "charge-mix").stdout)
    row = report["customers"][0]
    assert row["storage_lines"] >= 1
    assert row["handling_lines"] >= 1


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    bill_a_period(invoke)
    result = invoke("report", "charge-mix")
    assert result.exit_code == 0
    assert "CUSTOMER" in result.stdout
    assert "1 customers," in result.stdout
    assert "is handling work" in result.stdout


def test_a_month_is_the_month_the_period_ended_in(invoke: Invoke) -> None:
    bill_a_period(invoke)
    report = json.loads(invoke("--json", "report", "charge-mix", "--by-month").stdout)
    assert report["count"] == 1
    assert report["months"][0]["month"] == TOMORROW[:7]


def test_a_voided_bill_is_in_neither_half(invoke: Invoke) -> None:
    bill_a_period(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "billed the wrong customer")
    result = invoke("report", "charge-mix")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_a_since_day_after_the_bill_leaves_it_out(invoke: Invoke) -> None:
    bill_a_period(invoke)
    later = (TODAY + timedelta(days=30)).isoformat()
    result = invoke("report", "charge-mix", "--since", later)
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    bill_a_period(invoke)
    target = tmp_path / "mix.csv"
    result = invoke("report", "charge-mix", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0].startswith("CUSTOMER,RENT,WORK,OTHER,TOTAL,WORK %")
    assert "CUS-1" in text
