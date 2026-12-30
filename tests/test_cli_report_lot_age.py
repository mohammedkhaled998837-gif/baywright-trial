"""`bay report lot-age`: how old each lot is and how long it has left."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_the_lot_holding_stock_is_dated(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "lot-age", "--as-of", "2027-01-20").stdout)
    lot = payload["lots"][0]
    assert lot["code"] == "L-1"
    assert lot["sku"] == "MILK-1"
    assert lot["age_days"] >= 0
    assert lot["days_left"] is not None
    assert lot["quantity"] == "10"
    assert payload["undated"] == 0
    printed = invoke("report", "lot-age", "--as-of", "2027-01-20")
    assert "1 lots holding 10" in printed.stdout


def test_a_lot_with_no_expiry_is_counted_as_undated(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap")
    invoke("lot", "add", "--item", "SOAP-1", "--code", "L-9")
    with_quantity = invoke("--json", "report", "lot-age")
    assert json.loads(with_quantity.stdout)["undated"] == 0
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-2", "--item", "SOAP-1", "--quantity", "3", "--lot", "L-9")
    invoke("receipt", "post", "DN-2")
    payload = json.loads(invoke("--json", "report", "lot-age").stdout)
    assert payload["undated"] == 1
    undated = [row for row in payload["lots"] if row["code"] == "L-9"][0]
    assert undated["days_left"] is None


def test_no_lot_with_stock_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "lot-age")
    assert "no lot holds any stock" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "lot-age", "--csv", "-")
    assert written.stdout.splitlines()[0] == "LOT,SKU,AGE_DAYS,DAYS_LEFT,QUANTITY"
    assert written.stdout.splitlines()[1].startswith("L-1,MILK-1,")
