"""The write-off log: every unit somebody decided was gone."""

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


def test_a_write_off_is_listed_with_its_reason(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _write_off(invoke, "2", "damaged in a fall")
    report = json.loads(invoke("--json", "report", "write-off-log").stdout)
    assert report["count"] == 1
    assert report["write_offs"][0]["sku"] == "MILK-1"
    assert report["write_offs"][0]["quantity"] == "2"
    assert report["write_offs"][0]["reason"] == "damaged in a fall"
    assert report["write_offs"][0]["place"] == "A-01-01"
    result = invoke("report", "write-off-log")
    assert "1 write-offs" in result.stdout


def test_a_book_with_no_write_off_says_nothing_went(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "write-off-log")
    assert result.exit_code == 0
    assert "nothing has been written off" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _write_off(invoke, "1", "sample")
    target = tmp_path / "write-offs.csv"
    result = invoke("report", "write-off-log", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "AT,SKU,UNITS,PLACE,REASON"
