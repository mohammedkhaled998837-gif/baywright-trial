"""The item-spread page: how many shelves one item is scattered over."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_item_on_one_shelf_is_not_scattered(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "item-spread").stdout)
    assert found["count"] == 1
    entry = found["items"][0]
    assert entry["sku"] == "MILK-1"
    assert entry["locations"] == 1
    assert entry["on_hand"] == "10"
    assert found["scattered"] == 0


def test_an_item_on_two_shelves_is_counted_twice(invoke: Invoke) -> None:
    """A second delivery put away elsewhere puts the same item on two shelves."""
    seed_open_order(invoke)
    invoke(
        "location",
        "add",
        "--code",
        "A-01-02",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "2",
        "--capacity",
        "100",
    )
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "5",
        "--lot",
        "L-2",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "post", "DN-2")
    placed = invoke(
        "putaway",
        "place",
        "--item",
        "MILK-1",
        "--quantity",
        "5",
        "--lot",
        "L-2",
        "--location",
        "A-01-02",
    )
    assert placed.exit_code == 0, placed.stderr
    found = json.loads(invoke("--json", "report", "item-spread").stdout)
    entry = found["items"][0]
    assert entry["locations"] == 2
    assert entry["on_hand"] == "15"
    assert entry["smallest"] == "5"
    assert found["scattered"] == 1
    printed = invoke("report", "item-spread")
    assert "over more than one shelf" in printed.stdout


def test_nothing_on_a_shelf_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "item-spread")
    assert printed.exit_code == 0
    assert "nothing is on a shelf" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "spread.csv"
    printed = invoke("report", "item-spread", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of items" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,LOCATIONS,ON HAND,SMALLEST"
    assert lines[1] == "MILK-1,Milk 1L,1,10,10"
