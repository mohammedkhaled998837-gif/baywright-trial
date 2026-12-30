"""The empty-shelf page: active items with nothing in the building."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_item_with_stock_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "zero-stock")
    assert printed.exit_code == 0
    assert "every active item has something on the shelf" in printed.stdout


def test_an_empty_item_that_was_ordered_is_listed_first(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "BOLT-M8", "--quantity", "5")
    found = json.loads(invoke("--json", "report", "zero-stock").stdout)
    assert found["count"] == 1
    entry = found["items"][0]
    assert entry["sku"] == "BOLT-M8"
    assert entry["waiting_orders"] == 1
    assert found["waiting"] == 1
    printed = invoke("report", "zero-stock")
    assert "BOLT-M8" in printed.stdout
    assert "1 of them already ordered" in printed.stdout


def test_the_waiting_flag_narrows_to_the_ordered_ones(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("item", "add", "--sku", "NUT-M8", "--name", "Hex nut M8")
    found = json.loads(invoke("--json", "report", "zero-stock", "--waiting").stdout)
    assert found["count"] == 0
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "NUT-M8", "--quantity", "5")
    after = json.loads(invoke("--json", "report", "zero-stock", "--waiting").stdout)
    assert after["count"] == 1
    assert after["items"][0]["sku"] == "NUT-M8"


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    target = tmp_path / "zero.csv"
    printed = invoke("report", "zero-stock", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of items" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,WAITING ORDERS"
    assert lines[1] == "BOLT-M8,Hex bolt M8,0"
