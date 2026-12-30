"""The write-off places: where stock gets written off."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_write_offs_are_added_up_by_place(invoke: Invoke) -> None:
    seed_open_order(invoke)
    for quantity in ("2", "1"):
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
            "damaged",
        )
    report = json.loads(invoke("--json", "report", "write-off-places").stdout)
    assert report["count"] == 1
    assert report["places"][0]["place"] == "A-01-01"
    assert report["places"][0]["write_offs"] == 2
    assert report["places"][0]["quantity"] == "3"
    result = invoke("report", "write-off-places")
    assert "1 places have had stock written off" in result.stdout


def test_a_book_with_no_write_off_says_nothing_went(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "write-off-places")
    assert result.exit_code == 0
    assert "nothing has been written off" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke(
        "stock",
        "write-off",
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--location",
        "A-01-01",
        "--lot",
        "L-1",
        "--reason",
        "sample",
    )
    target = tmp_path / "places.csv"
    result = invoke("report", "write-off-places", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "PLACE,WRITE-OFFS,UNITS"
