"""The dribs report: suppliers delivering in pieces."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _posted(invoke: Invoke, number: str, lot: str) -> None:
    """One more posted delivery of the seeded item from the seeded supplier."""
    invoke("receipt", "add", "--number", number, "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        number,
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--lot",
        lot,
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "post", number)


def test_a_supplier_with_three_deliveries_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _posted(invoke, "DN-2", "L-2")
    _posted(invoke, "DN-3", "L-3")
    report = json.loads(invoke("--json", "report", "supplier-drip").stdout)
    assert report["count"] == 1
    assert report["suppliers"][0]["code"] == "SUP-1"
    assert report["suppliers"][0]["deliveries"] == 3
    result = invoke("report", "supplier-drip")
    assert "1 suppliers are delivering in pieces this week" in result.stdout


def test_a_supplier_with_two_deliveries_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _posted(invoke, "DN-2", "L-2")
    result = invoke("report", "supplier-drip")
    assert result.exit_code == 0
    assert "no supplier is delivering in pieces this week" in result.stdout


def test_a_draft_receipt_does_not_count(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "add", "--number", "DN-3", "--supplier", "SUP-1")
    result = invoke("report", "supplier-drip")
    assert "no supplier is delivering in pieces this week" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _posted(invoke, "DN-2", "L-2")
    _posted(invoke, "DN-3", "L-3")
    target = tmp_path / "drip.csv"
    result = invoke("report", "supplier-drip", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SUPPLIER,DELIVERIES"
