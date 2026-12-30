"""The blocked-stock page: what may not be sold and is still on the shelf."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_active_item_is_not_blocked_stock(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "blocked-stock")
    assert printed.exit_code == 0
    assert "no blocked or archived item is holding stock" in printed.stdout


def test_a_blocked_item_holding_stock_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "set-status", "MILK-1", "blocked")
    found = json.loads(invoke("--json", "report", "blocked-stock").stdout)
    assert found["count"] == 1
    entry = found["items"][0]
    assert entry["sku"] == "MILK-1"
    assert entry["status"] == "blocked"
    assert entry["quantity"] == "10"
    assert entry["locations"] == 1
    printed = invoke("report", "blocked-stock")
    assert "MILK-1" in printed.stdout
    assert "1 items that may not be sold" in printed.stdout


def test_a_blocked_item_with_no_stock_is_left_out(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("item", "set-status", "BOLT-M8", "blocked")
    found = json.loads(invoke("--json", "report", "blocked-stock").stdout)
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "set-status", "MILK-1", "blocked")
    target = tmp_path / "blocked.csv"
    printed = invoke("report", "blocked-stock", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of items" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,STATUS,QUANTITY,LOCATIONS"
    assert lines[1] == "MILK-1,Milk 1L,blocked,10,1"
