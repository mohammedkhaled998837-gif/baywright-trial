"""The reorder page: what is at or below the level somebody said to buy at."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_item_nobody_decided_about_is_listed_as_undecided(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "reorder").stdout)
    assert found["count"] == 0
    assert found["undecided"] == ["MILK-1"]
    printed = invoke("report", "reorder")
    assert "nothing is at its reorder level" in printed.stdout
    assert "no reorder level" in printed.stdout


def test_an_item_at_its_level_is_listed_with_what_to_buy(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "reorder", "MILK-1", "--at", "12")
    found = json.loads(invoke("--json", "report", "reorder").stdout)
    assert found["count"] == 1
    assert found["undecided"] == []
    item = found["items"][0]
    assert item["sku"] == "MILK-1"
    assert item["on_hand"] == "10"
    assert item["reorder_at"] == "12"
    assert item["short_by"] == "2"


def test_an_item_above_its_level_is_left_alone(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "reorder", "MILK-1", "--at", "4")
    found = json.loads(invoke("--json", "report", "reorder").stdout)
    assert found["count"] == 0


def test_the_level_can_be_read_and_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "reorder", "MILK-1", "--at", "12")
    shown = invoke("item", "reorder", "MILK-1")
    assert "reordered at 12" in shown.stdout
    invoke("item", "reorder", "MILK-1", "--clear")
    cleared = json.loads(invoke("--json", "item", "show", "MILK-1").stdout)
    assert cleared["reorder_point"] is None


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "reorder", "MILK-1", "--at", "12")
    target = tmp_path / "reorder.csv"
    printed = invoke("report", "reorder", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of items to reorder" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,ON HAND,REORDER AT,SHORT BY"
    assert lines[1] == "MILK-1,Milk 1L,10,12,2"
