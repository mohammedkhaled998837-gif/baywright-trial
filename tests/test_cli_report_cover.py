"""The cover page: how many days of each item are left at the rate it ships."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def ship_it_all(invoke: Invoke) -> None:
    """Ship the seeded order, so the item has a real shipment in the ledger."""
    invoke("allocate", "SO-1")
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")


def test_an_item_with_no_shipments_has_no_measured_cover(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "cover").stdout)
    assert found["count"] == 1
    item = found["items"][0]
    assert item["sku"] == "MILK-1"
    assert item["on_hand"] == "10"
    assert item["shipped"] == "0"
    assert item["days_of_cover"] is None
    printed = invoke("report", "cover")
    assert "no shipments" in printed.stdout


def test_the_cover_is_the_stock_over_the_rate_it_left_at(invoke: Invoke) -> None:
    seed_open_order(invoke)
    ship_it_all(invoke)
    found = json.loads(invoke("--json", "report", "cover").stdout)
    item = found["items"][0]
    assert item["shipped"] == "4"
    assert item["on_hand"] == "6"
    assert item["days_of_cover"] == 42.0


def test_an_item_with_nothing_left_is_named_out(invoke: Invoke) -> None:
    seed_open_order(invoke, stocked="4", ordered="4")
    ship_it_all(invoke)
    found = json.loads(invoke("--json", "report", "cover").stdout)
    item = found["items"][0]
    assert item["out"] is True
    assert item["days_of_cover"] == 0.0
    printed = invoke("report", "cover")
    assert "out" in printed.stdout
    assert "1 out" in printed.stdout


def test_the_page_can_be_narrowed_to_the_items_that_run_out(invoke: Invoke) -> None:
    """Cover is stock over rate, so a third of a window's shipments left is always thin."""
    seed_open_order(invoke, stocked="4", ordered="3")
    ship_it_all(invoke)
    thin = json.loads(invoke("--json", "report", "cover", "--thin").stdout)
    assert thin["count"] == 1
    assert thin["items"][0]["days_of_cover"] < 28


def test_an_item_that_never_shipped_is_not_called_thin(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "cover", "--thin").stdout)
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    ship_it_all(invoke)
    target = tmp_path / "cover.csv"
    printed = invoke("report", "cover", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of items" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,ON HAND,SHIPPED,DAYS LEFT"
    assert lines[1].startswith("MILK-1,Milk 1L,6,4,")
