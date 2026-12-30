"""The lot-fragmentation report: items spread over too many lots."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _receive(invoke: Invoke, number: str, lot: str, quantity: str) -> None:
    """One posted receipt of the seeded item on its own lot, placed on the shelf."""
    invoke("receipt", "add", "--number", number, "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        number,
        "--item",
        "MILK-1",
        "--quantity",
        quantity,
        "--lot",
        lot,
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "post", number)
    invoke(
        "putaway",
        "place",
        "--item",
        "MILK-1",
        "--quantity",
        quantity,
        "--lot",
        lot,
        "--location",
        "A-01-01",
    )


def test_an_item_in_four_lots_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    for index in range(3):
        _receive(invoke, f"DN-{index + 2}", f"L-{index + 2}", "2")
    report = json.loads(invoke("--json", "report", "lot-fragmentation").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "MILK-1"
    assert report["items"][0]["lots"] == 4
    assert report["items"][0]["quantity"] == "16"
    result = invoke("report", "lot-fragmentation")
    assert "1 items are spread over four or more lots" in result.stdout


def test_an_item_in_two_lots_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _receive(invoke, "DN-2", "L-2", "2")
    result = invoke("report", "lot-fragmentation")
    assert result.exit_code == 0
    assert "no item is spread over four lots" in result.stdout


def test_a_book_with_no_stock_says_nothing_is_fragmented(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "lot-fragmentation")
    assert result.exit_code == 0
    assert "no item is spread over four lots" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    for index in range(3):
        _receive(invoke, f"DN-{index + 2}", f"L-{index + 2}", "2")
    target = tmp_path / "lots.csv"
    result = invoke("report", "lot-fragmentation", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,LOTS,UNITS"
