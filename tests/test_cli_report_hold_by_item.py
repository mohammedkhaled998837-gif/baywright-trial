"""`bay report hold-by-item`: which items cannot be sold."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_the_held_item_is_named_with_its_stock(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    payload = json.loads(invoke("--json", "report", "hold-by-item").stdout)
    assert payload["lots"] == 1
    item = payload["items"][0]
    assert item["sku"] == "MILK-1"
    assert item["lots"] == 1
    assert item["quantity"] == "10"
    printed = invoke("report", "hold-by-item")
    assert "1 held lots of 1 items, 10 held" in printed.stdout


def test_nothing_held_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "hold-by-item")
    assert "nothing is on hold" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    written = invoke("report", "hold-by-item", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,LOTS,QUANTITY"
    assert "MILK-1,1,10" in written.stdout


def test_a_held_lot_with_no_stock_is_not_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-2", "--expires", "2027-06-01")
    invoke("lot", "hold", "L-2", "--reason", "paperwork missing")
    payload = json.loads(invoke("--json", "report", "hold-by-item").stdout)
    assert payload["items"] == []
