"""The one-item-suppliers report: suppliers that ever brought one product."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_supplier_with_one_item_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "suppliers-one-item").stdout)
    assert report["count"] == 1
    assert report["suppliers"][0]["code"] == "SUP-1"
    assert report["suppliers"][0]["sku"] == "MILK-1"
    result = invoke("report", "suppliers-one-item")
    assert "1 suppliers deliver one item only" in result.stdout


def test_a_supplier_with_two_items_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-2", "--item", "SOAP-1", "--quantity", "4", "--lot", "L-2")
    result = invoke("report", "suppliers-one-item")
    assert "SUP-1" not in result.stdout
    assert "no supplier delivers a single item" in result.stdout


def test_a_book_with_no_receipt_says_nothing_is_listed(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "suppliers-one-item")
    assert result.exit_code == 0
    assert "no supplier delivers a single item" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "suppliers.csv"
    result = invoke("report", "suppliers-one-item", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME,SKU"
