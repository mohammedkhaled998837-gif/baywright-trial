"""The last-unit report: items holding exactly one unit."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_item_down_to_one_unit_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-2", "--item", "SOAP-1", "--quantity", "1", "--lot", "L-3")
    invoke("receipt", "post", "DN-2")
    report = json.loads(invoke("--json", "report", "stock-single-unit").stdout)
    assert report["count"] == 1
    assert report["stock"][0]["sku"] == "SOAP-1"
    assert report["stock"][0]["quantity"] == "1"
    result = invoke("report", "stock-single-unit")
    assert "1 items are down to one unit" in result.stdout


def test_an_item_with_ten_units_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "stock-single-unit")
    assert result.exit_code == 0
    assert "no item is down to one unit" in result.stdout


def test_a_book_with_no_stock_says_nothing_is_down_to_one(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "stock-single-unit")
    assert result.exit_code == 0
    assert "no item is down to one unit" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-2", "--item", "SOAP-1", "--quantity", "1", "--lot", "L-3")
    invoke("receipt", "post", "DN-2")
    target = tmp_path / "units.csv"
    result = invoke("report", "stock-single-unit", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS,PLACES"
