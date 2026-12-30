"""`bay report receipt-cancel-share`: which suppliers' deliveries were cancelled."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_cancelled_receipt_is_counted_against_its_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "cancel", "DN-2")
    payload = json.loads(invoke("--json", "report", "receipt-cancel-share").stdout)
    row = payload["suppliers"][0]
    assert row["supplier"] == "SUP-1"
    assert row["receipts"] == 2
    assert row["cancelled"] == 1
    assert row["share"] == 50
    printed = invoke("report", "receipt-cancel-share")
    assert "1 of 2 receipts cancelled by 1 suppliers" in printed.stdout


def test_a_supplier_who_never_cancels_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "receipt-cancel-share")
    assert "no supplier cancelled a receipt" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "cancel", "DN-2")
    written = invoke("report", "receipt-cancel-share", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SUPPLIER,RECEIPTS,CANCELLED,SHARE"
    assert written.stdout.splitlines()[1] == "SUP-1,2,1,50%"
