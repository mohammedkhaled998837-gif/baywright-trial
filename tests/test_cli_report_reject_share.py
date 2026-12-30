"""`bay report reject-share`: how much of each supplier's stock was rejected."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_rejected_lot_is_counted_against_its_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "rejected")
    payload = json.loads(invoke("--json", "report", "reject-share").stdout)
    row = payload["suppliers"][0]
    assert row["supplier"] == "SUP-1"
    assert row["lots"] == 1
    assert row["rejected"] == 1
    assert row["share"] == 100
    printed = invoke("report", "reject-share")
    assert "1 of 1 lots rejected by 1 suppliers" in printed.stdout


def test_a_supplier_with_no_rejection_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "reject-share")
    assert "no supplier had stock rejected" in printed.stdout


def test_the_share_counts_lots_not_quantity(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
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
    invoke("lot", "set-status", "L-1", "rejected")
    payload = json.loads(invoke("--json", "report", "reject-share").stdout)
    row = payload["suppliers"][0]
    assert row["lots"] == 2
    assert row["rejected"] == 1
    assert row["share"] == 50


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "set-status", "L-1", "rejected")
    written = invoke("report", "reject-share", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SUPPLIER,LOTS,REJECTED,SHARE"
    assert written.stdout.splitlines()[1] == "SUP-1,1,1,100%"


def test_a_lot_with_no_supplier_is_not_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-3", "--expires", "2027-06-01")
    invoke("lot", "set-status", "L-1", "rejected")
    payload = json.loads(invoke("--json", "report", "reject-share").stdout)
    assert payload["lots"] == 1
    assert payload["suppliers"][0]["supplier"] == "SUP-1"
