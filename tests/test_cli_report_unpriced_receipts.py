"""The unpriced-receipts report: posted deliveries no handling charge covers."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_receipt(invoke: Invoke, *, number: str = "DN-1") -> str:
    """A posted receipt, and the number the warehouse gave it."""
    invoke("init")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("receipt", "add", "--number", number, "--supplier", "SUP-1")
    invoke("receipt", "add-line", number, "--item", "MILK-1", "--quantity", "10")
    invoke("receipt", "post", number)
    return number


def test_a_posted_receipt_with_no_charge_is_named(invoke: Invoke) -> None:
    number = a_receipt(invoke)
    report = json.loads(invoke("--json", "report", "unpriced-receipts").stdout)
    assert report["count"] >= 1
    assert number in [row["receipt"] for row in report["receipts"]]


def test_the_handling_run_takes_it_off_the_page(invoke: Invoke) -> None:
    a_receipt(invoke)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.10", "--from", YESTERDAY)
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)
    result = invoke("report", "unpriced-receipts")
    assert result.exit_code == 0
    assert "every posted receipt is priced" in result.stdout


def test_the_age_follows_the_day_it_is_asked_on(invoke: Invoke) -> None:
    a_receipt(invoke)
    later = (TODAY + timedelta(days=10)).isoformat()
    report = json.loads(invoke("--json", "report", "unpriced-receipts", "--as-of", later).stdout)
    assert all(row["days"] == 10 for row in report["receipts"])


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_receipt(invoke)
    result = invoke("report", "unpriced-receipts")
    assert result.exit_code == 0
    assert "RECEIPT" in result.stdout
    assert "priced nowhere" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_receipt(invoke)
    target = tmp_path / "unpriced.csv"
    result = invoke("report", "unpriced-receipts", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "RECEIPT,SUPPLIER,POSTED,DAYS"
