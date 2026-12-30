"""The mixed-locations report: shelves holding more than one item."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _second_item_on_the_shelf(invoke: Invoke) -> None:
    """Two items received fresh into one location that allows mixing."""
    invoke(
        "location",
        "add",
        "--code",
        "M-1",
        "--aisle",
        "2",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "100",
        "--mixed-items",
        "--max-lots",
        "4",
    )
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--lot",
        "L-7",
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "add-line", "DN-2", "--item", "SOAP-1", "--quantity", "4", "--lot", "L-8")
    invoke("receipt", "post", "DN-2")
    invoke(
        "putaway",
        "place",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--lot",
        "L-7",
        "--location",
        "M-1",
    )
    invoke(
        "putaway",
        "place",
        "--item",
        "SOAP-1",
        "--quantity",
        "4",
        "--lot",
        "L-8",
        "--location",
        "M-1",
    )


def test_a_shelf_with_two_items_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_item_on_the_shelf(invoke)
    report = json.loads(invoke("--json", "report", "mixed-locations").stdout)
    assert report["count"] == 1
    assert report["locations"][0]["code"] == "M-1"
    assert report["locations"][0]["items"] == 2
    result = invoke("report", "mixed-locations")
    assert "1 locations hold more than one item" in result.stdout


def test_a_shelf_with_one_item_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "mixed-locations")
    assert result.exit_code == 0
    assert "no location holds more than one item" in result.stdout


def test_a_book_with_no_stock_says_nothing_is_mixed(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "mixed-locations")
    assert result.exit_code == 0
    assert "no location holds more than one item" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _second_item_on_the_shelf(invoke)
    target = tmp_path / "mixed.csv"
    result = invoke("report", "mixed-locations", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOCATION,ITEMS,MIXING ALLOWED"
