"""`bay report supplier-share`: how much of the building came from each supplier."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_the_supplier_that_sent_the_stock_is_named(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "supplier-share").stdout)
    row = payload["suppliers"][0]
    assert row["supplier"] == "SUP-1"
    assert row["lots"] == 1
    assert row["share"] == 100
    assert payload["top"] == 100
    printed = invoke("report", "supplier-share")
    assert "1 suppliers sent 1 lots, the largest 100%" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "supplier-share", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SUPPLIER,LOTS,SHARE"
    assert written.stdout.splitlines()[1] == "SUP-1,1,100%"


def test_a_lot_with_no_supplier_is_not_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-3", "--expires", "2027-06-01")
    payload = json.loads(invoke("--json", "report", "supplier-share").stdout)
    assert payload["lots"] == 1


def test_no_supplier_at_all_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "supplier-share")
    assert "no lot came from a supplier" in printed.stdout
