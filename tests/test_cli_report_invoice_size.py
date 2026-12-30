"""The invoice-size report: how the billed money is spread over bill size."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def a_bill(invoke: Invoke, *, number: str = "INV-1") -> float:
    """A priced period, invoiced to one customer, with its total."""
    price_a_period(invoke)
    issued = json.loads(
        invoke(
            "--json",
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
        ).stdout
    )
    return float(issued["total"])


def test_a_small_bill_lands_in_the_first_band(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "invoice-size").stdout)
    assert report["count"] == 1
    assert report["bands"][0]["size"] == "under 100"
    assert report["bands"][0]["bills"] == 1


def test_the_bands_are_the_fixed_ones(invoke: Invoke) -> None:
    a_bill(invoke)
    report = json.loads(invoke("--json", "report", "invoice-size").stdout)
    order = ["under 100", "100 to 500", "500 to 2000", "over 2000"]
    labels = [band["size"] for band in report["bands"]]
    assert labels == sorted(labels, key=order.index)


def test_a_voided_bill_is_in_no_band(invoke: Invoke) -> None:
    a_bill(invoke)
    invoke("invoice", "void", "INV-1", "--reason", "wrong customer")
    result = invoke("report", "invoice-size")
    assert result.exit_code == 0
    assert "no bill has been issued yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    a_bill(invoke)
    result = invoke("report", "invoice-size")
    assert result.exit_code == 0
    assert "SIZE" in result.stdout
    assert "most of it in the" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    a_bill(invoke)
    target = tmp_path / "sizes.csv"
    result = invoke("report", "invoice-size", "--csv", str(target))
    assert result.exit_code == 0
    text = target.read_text()
    assert text.splitlines()[0] == "SIZE,BILLS,CHARGED"
    assert "under 100" in text
