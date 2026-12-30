"""The transfer log: stock that moved inside the building."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _second_location(invoke: Invoke) -> None:
    """A second shelf the same stock can move to."""
    invoke(
        "location",
        "add",
        "--code",
        "B-01-01",
        "--aisle",
        "2",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
    )


def _transfer(invoke: Invoke, quantity: str, note: str | None = None) -> None:
    """One transfer of the seeded stock between the two shelves."""
    arguments = [
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        quantity,
        "--from",
        "A-01-01",
        "--to",
        "B-01-01",
        "--lot",
        "L-1",
    ]
    if note is not None:
        arguments.extend(["--note", note])
    invoke(*arguments)


def test_a_transfer_is_listed_with_both_legs(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_location(invoke)
    _transfer(invoke, "4", "re-slotted")
    report = json.loads(invoke("--json", "report", "transfer-log").stdout)
    assert report["count"] == 2
    sides = {(row["from"], row["to"]) for row in report["transfers"]}
    assert sides == {("A-01-01", "B-01-01")}
    assert report["transfers"][0]["quantity"] == "4"
    assert report["transfers"][0]["note"] == "re-slotted"
    result = invoke("report", "transfer-log")
    assert "2 transfers" in result.stdout


def test_a_book_with_no_transfer_says_nothing_moved(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "transfer-log")
    assert result.exit_code == 0
    assert "nothing has been transferred" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _second_location(invoke)
    _transfer(invoke, "1")
    target = tmp_path / "transfers.csv"
    result = invoke("report", "transfer-log", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "AT,SKU,UNITS,FROM,TO,NOTE"
