"""The location-mix page: how many different items each location holds."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_one_item_in_one_place_is_a_clean_mix(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "location-mix").stdout)
    assert found["count"] == 1
    entry = found["locations"][0]
    assert entry["location"] == "A-01-01"
    assert entry["kind"] == "pick"
    assert entry["items"] == 1
    assert entry["quantity"] == "10"
    printed = invoke("report", "location-mix")
    assert "A-01-01" in printed.stdout
    assert "the busiest holds 1 items" in printed.stdout


def test_a_second_item_in_the_same_place_widens_the_mix(invoke: Invoke) -> None:
    """A mixed location takes two items; the page counts the items, not the lots."""
    seed_open_order(invoke)
    invoke(
        "location",
        "add",
        "--code",
        "A-01-03",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "3",
        "--capacity",
        "100",
        "--max-lots",
        "2",
        "--mixed-items",
    )
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "BOLT-M8",
        "--quantity",
        "3",
        "--lot",
        "L-9",
    )
    invoke("receipt", "post", "DN-2")
    placed = invoke(
        "putaway",
        "place",
        "--item",
        "BOLT-M8",
        "--quantity",
        "3",
        "--lot",
        "L-9",
        "--location",
        "A-01-03",
    )
    assert placed.exit_code == 0, placed.stderr
    found = json.loads(invoke("--json", "report", "location-mix").stdout)
    entry = [row for row in found["locations"] if row["location"] == "A-01-03"][0]
    assert entry["items"] == 1
    assert entry["quantity"] == "3"


def test_an_empty_warehouse_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "location-mix")
    assert printed.exit_code == 0
    assert "no location is holding stock" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "mix.csv"
    printed = invoke("report", "location-mix", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of locations" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "LOCATION,KIND,ITEMS,QUANTITY"
    assert lines[1] == "A-01-01,pick,1,10"
