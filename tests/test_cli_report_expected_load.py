"""The busy-dock report: days with more deliveries than the dock can take."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _due_on(invoke: Invoke, number: str, day: str) -> None:
    """A draft receipt from the seeded supplier expected on one day."""
    invoke("receipt", "add", "--number", number, "--supplier", "SUP-1", "--expected", day)


def test_a_day_with_three_deliveries_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    for index in range(3):
        _due_on(invoke, f"DN-{index + 2}", "2027-01-05")
    report = json.loads(invoke("--json", "report", "expected-load").stdout)
    assert report["count"] == 1
    assert report["days"][0]["expected_on"] == "2027-01-05"
    assert report["days"][0]["receipts"] == 3
    result = invoke("report", "expected-load")
    assert "1 days have three or more deliveries due" in result.stdout


def test_a_day_with_two_deliveries_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    for index in range(2):
        _due_on(invoke, f"DN-{index + 2}", "2027-01-05")
    result = invoke("report", "expected-load")
    assert result.exit_code == 0
    assert "no day has three deliveries due" in result.stdout


def test_a_receipt_with_no_date_does_not_count(invoke: Invoke) -> None:
    seed_open_order(invoke)
    for index in range(3):
        invoke("receipt", "add", "--number", f"DN-{index + 2}", "--supplier", "SUP-1")
    result = invoke("report", "expected-load")
    assert "no day has three deliveries due" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    for index in range(3):
        _due_on(invoke, f"DN-{index + 2}", "2027-01-05")
    target = tmp_path / "load.csv"
    result = invoke("report", "expected-load", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "EXPECTED ON,RECEIPTS,SUPPLIERS"
