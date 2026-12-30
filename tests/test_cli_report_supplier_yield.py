"""The supplier-yield report: what each supplier's deliveries cost to handle."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_receipt(invoke: Invoke, *, number: str = "DN-1", quantity: str = "10") -> None:
    """A posted receipt from one supplier."""
    invoke("init")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("receipt", "add", "--number", number, "--supplier", "SUP-1")
    invoke("receipt", "add-line", number, "--item", "MILK-1", "--quantity", quantity)
    invoke("receipt", "post", number)


def a_charged_receipt(invoke: Invoke) -> None:
    """A receipt priced by a handling run."""
    a_receipt(invoke)
    invoke("handling", "rate", "set", "--kind", "receipt", "--rate", "0.25", "--from", YESTERDAY)
    invoke("handling", "run", "--from", YESTERDAY, "--to", TOMORROW)


def test_a_supplier_is_one_row(invoke: Invoke) -> None:
    a_charged_receipt(invoke)
    report = json.loads(invoke("--json", "report", "supplier-yield").stdout)
    assert report["count"] == 1
    row = report["suppliers"][0]
    assert row["documents"] == 1
    assert row["units"] == 10
    assert row["charged"] == "2.50"
    assert row["each"] == "2.50"


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_charged_receipt(invoke)
    result = invoke("report", "supplier-yield")
    assert result.exit_code == 0
    assert "SUPPLIER" in result.stdout
    assert "a delivery" in result.stdout


def test_an_unpriced_delivery_is_not_on_the_page(invoke: Invoke) -> None:
    a_receipt(invoke)
    result = invoke("report", "supplier-yield")
    assert result.exit_code == 0
    assert "no delivery has been charged for yet" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_charged_receipt(invoke)
    target = tmp_path / "suppliers.csv"
    result = invoke("report", "supplier-yield", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "SUPPLIER,DOCUMENTS,UNITS,CHARGED,EACH"
