"""The bill-check report: whether every bill still adds up to its own lines."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from baywright.db.connection import Database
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


def test_a_bill_that_adds_up_is_not_on_the_page(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    result = invoke("report", "bill-check")
    assert result.exit_code == 0
    assert "every bill adds up to its own lines" in result.stdout


def test_the_all_flag_lists_the_bills_that_add_up(invoke: Invoke) -> None:
    price_a_period(invoke)
    issue(invoke)
    report = json.loads(invoke("--json", "report", "bill-check", "--all").stdout)
    assert report["count"] == 1
    row = report["bills"][0]
    assert row["invoice"] == "INV-1"
    assert row["off"] == "adds up"
    assert row["lines"] >= 2


def test_a_subtotal_that_disagrees_with_its_lines_is_named(
    invoke: Invoke, database: Database
) -> None:
    price_a_period(invoke)
    issue(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET subtotal_cents = subtotal_cents + 100")
    report = json.loads(invoke("--json", "report", "bill-check").stdout)
    assert report["count"] == 1
    assert "subtotal" in report["bills"][0]["off"]
    assert "total" in report["bills"][0]["off"]


def test_a_tax_that_is_not_the_rate_on_the_bill_is_named(
    invoke: Invoke, database: Database
) -> None:
    price_a_period(invoke)
    issue(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET tax_cents = tax_cents + 7, total_cents = total_cents + 7")
    report = json.loads(invoke("--json", "report", "bill-check").stdout)
    assert report["count"] == 1
    assert report["bills"][0]["off"] == "tax"


def test_a_voided_bill_is_never_checked(invoke: Invoke, database: Database) -> None:
    price_a_period(invoke)
    issue(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET subtotal_cents = subtotal_cents + 100")
    result = invoke("report", "bill-check")
    assert result.exit_code == 0
    assert "every bill adds up to its own lines" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke, database: Database) -> None:
    price_a_period(invoke)
    issue(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET total_cents = total_cents + 1")
    result = invoke("report", "bill-check")
    assert result.exit_code == 0
    assert "INVOICE" in result.stdout
    assert "1 bills do not add up to their own lines" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, database: Database, tmp_path: Path) -> None:
    price_a_period(invoke)
    issue(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE invoice SET subtotal_cents = subtotal_cents + 100")
    target = tmp_path / "checks.csv"
    result = invoke("report", "bill-check", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0].startswith("INVOICE,CUSTOMER,LINES,LINES TOTAL")
    assert "INV-1" in text
