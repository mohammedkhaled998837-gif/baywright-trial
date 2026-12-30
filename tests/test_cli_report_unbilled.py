"""The unbilled report: priced work that no live bill has picked up."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def issue(invoke: Invoke, *, number: str = "INV-1") -> None:
    """Bill the priced period to one customer."""
    invoke(
        "invoice",
        "issue",
        "--number",
        number,
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )


def test_a_priced_period_with_no_bill_is_named(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "unbilled").stdout)
    assert report["count"] >= 2
    kinds = {row["kind"] for row in report["charges"]}
    assert kinds == {"storage", "handling"}
    assert float(report["total"]) > 0


def test_the_bill_takes_the_charges_off_the_page(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    result = invoke("report", "unbilled")
    assert result.exit_code == 0
    assert "every priced charge is on a bill" in result.stdout


def test_a_voided_bill_leaves_its_charges_unbilled_again(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "went to the wrong customer")
    report = json.loads(invoke("--json", "report", "unbilled").stdout)
    assert report["count"] >= 2
    assert float(report["total"]) > 0


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    price_a_period(invoke)
    result = invoke("report", "unbilled")
    assert result.exit_code == 0
    assert "CHARGE" in result.stdout
    assert "have no bill, from" in result.stdout


def test_a_period_is_one_line_with_its_charges_counted(invoke: Invoke) -> None:
    price_a_period(invoke)
    report = json.loads(invoke("--json", "report", "unbilled", "--by-period").stdout)
    assert report["count"] == 2
    storage = [row for row in report["periods"] if row["kind"] == "storage"][0]
    assert storage["charges"] >= 1
    assert storage["period_start"] == YESTERDAY
    assert storage["period_end"] == TOMORROW


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    price_a_period(invoke)
    target = tmp_path / "unbilled.csv"
    result = invoke("report", "unbilled", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "CHARGE,KIND,PERIOD START,PERIOD END,AMOUNT"
    assert "storage" in text
