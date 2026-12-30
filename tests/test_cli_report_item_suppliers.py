"""`bay report item-suppliers`: which suppliers each item came from."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_the_item_sent_by_one_supplier_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "item-suppliers").stdout)
    row = payload["items"][0]
    assert row["sku"] == "MILK-1"
    assert row["suppliers"] == 1
    assert row["lots"] == 1
    assert row["largest"] == 1
    assert payload["single"] == 1
    printed = invoke("report", "item-suppliers")
    assert "1 items, 1 of them from one supplier only" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "item-suppliers", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,SUPPLIERS,LOTS,LARGEST"
    assert written.stdout.splitlines()[1] == "MILK-1,1,1,1"


def test_an_item_from_two_suppliers_is_not_single_sourced(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Dairy", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-2")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "4",
        "--lot",
        "L-2",
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "post", "DN-2")
    payload = json.loads(invoke("--json", "report", "item-suppliers").stdout)
    row = payload["items"][0]
    assert row["suppliers"] == 2
    assert row["lots"] == 2
    assert payload["single"] == 0


def test_no_item_at_all_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "item-suppliers")
    assert "no item came from a supplier" in printed.stdout
