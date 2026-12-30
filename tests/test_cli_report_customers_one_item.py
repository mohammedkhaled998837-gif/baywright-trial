"""The one-item-customers report: customers the catalogue never reached."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_with_one_item_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "customers-one-item").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    assert report["customers"][0]["sku"] == "MILK-1"
    result = invoke("report", "customers-one-item")
    assert "1 customers have only ever bought one item" in result.stdout


def test_a_customer_with_two_items_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "SOAP-1", "--quantity", "2")
    result = invoke("report", "customers-one-item")
    assert "CUS-1" not in result.stdout
    assert "every customer has bought more than one item" in result.stdout


def test_a_book_with_no_order_says_nothing_is_listed(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "customers-one-item")
    assert result.exit_code == 0
    assert "every customer has bought more than one item" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "customers.csv"
    result = invoke("report", "customers-one-item", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME,SKU"
