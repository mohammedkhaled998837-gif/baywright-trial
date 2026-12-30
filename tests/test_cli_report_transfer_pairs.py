"""The transfer pairs: which places stock moves between."""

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


def test_a_pair_is_added_up(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_location(invoke)
    for quantity in ("2", "3"):
        invoke(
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
        )
    report = json.loads(invoke("--json", "report", "transfer-pairs").stdout)
    assert report["count"] == 1
    busiest = report["pairs"][0]
    assert (busiest["from"], busiest["to"]) == ("A-01-01", "B-01-01")
    assert busiest["moves"] == 4
    assert busiest["quantity"] == "10"
    result = invoke("report", "transfer-pairs")
    assert "1 pairs of places stock moves between" in result.stdout


def test_a_book_with_no_transfer_says_nothing_moved(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "transfer-pairs")
    assert result.exit_code == 0
    assert "nothing has been transferred" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _second_location(invoke)
    invoke(
        "stock",
        "move",
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--from",
        "A-01-01",
        "--to",
        "B-01-01",
        "--lot",
        "L-1",
    )
    target = tmp_path / "pairs.csv"
    result = invoke("report", "transfer-pairs", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "FROM,TO,MOVES,UNITS"
