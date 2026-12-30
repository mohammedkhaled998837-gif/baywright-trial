"""The item-spread report: how many places each item is sitting in."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_item_sits_in_the_places_that_hold_it(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "item-places").stdout)
    assert report["count"] >= 1
    row = report["items"][0]
    assert row["sku"] == "MILK-1"
    assert row["places"] >= 1
    assert row["units"] >= 1


def test_an_empty_shelf_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "item-places")
    assert result.exit_code == 0
    assert "nothing is on the shelves" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "item-places")
    assert result.exit_code == 0
    assert "PLACES" in result.stdout
    assert "sits in" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "spread.csv"
    result = invoke("report", "item-places", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,PLACES,UNITS"
