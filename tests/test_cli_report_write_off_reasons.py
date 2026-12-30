"""The write-off reasons: what the stock was written off for."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _write_off(invoke: Invoke, quantity: str, reason: str) -> None:
    """One write-off of the seeded stock, at the shelf it sits on."""
    invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        quantity,
        "--location",
        "A-01-01",
        "--lot",
        "L-1",
        "--reason",
        reason,
    )


def test_the_reasons_are_added_up(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _write_off(invoke, "2", "damaged")
    _write_off(invoke, "1", "damaged")
    _write_off(invoke, "1", "sample")
    report = json.loads(invoke("--json", "report", "write-off-reasons").stdout)
    assert report["count"] == 2
    assert report["reasons"][0]["reason"] == "damaged"
    assert report["reasons"][0]["write_offs"] == 2
    assert report["reasons"][0]["quantity"] == "3"
    result = invoke("report", "write-off-reasons")
    assert "2 reasons the stock went" in result.stdout


def test_a_book_with_no_write_off_says_nothing_went(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "write-off-reasons")
    assert result.exit_code == 0
    assert "nothing has been written off" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _write_off(invoke, "1", "expired")
    target = tmp_path / "reasons.csv"
    result = invoke("report", "write-off-reasons", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "REASON,WRITE-OFFS,UNITS"
