"""The write-off items: which products keep going to waste."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_write_offs_are_added_up_by_item(invoke: Invoke) -> None:
    seed_open_order(invoke)
    for quantity in ("3", "2"):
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
            "expired",
        )
    report = json.loads(invoke("--json", "report", "write-off-items").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "MILK-1"
    assert report["items"][0]["write_offs"] == 2
    assert report["items"][0]["quantity"] == "5"
    result = invoke("report", "write-off-items")
    assert "1 items have been written off" in result.stdout


def test_a_book_with_no_write_off_says_nothing_went(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "write-off-items")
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
    target = tmp_path / "items.csv"
    result = invoke("report", "write-off-items", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,WRITE-OFFS,UNITS"
