"""`bay report lot-hold-reasons`: why stock keeps stopping."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_one_reason_is_listed_with_its_stock(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    payload = json.loads(invoke("--json", "report", "lot-hold-reasons").stdout)
    assert payload["lots"] == 1
    reason = payload["reasons"][0]
    assert reason["reason"] == "damaged pallet"
    assert reason["quantity"] == "10"
    printed = invoke("report", "lot-hold-reasons")
    assert "1 reasons, 1 lots on hold, 10 standing" in printed.stdout


def test_the_same_reason_in_another_case_is_one_row(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-2", "--expires", "2027-06-01")
    invoke("lot", "hold", "L-2", "--reason", "Damaged pallet")
    payload = json.loads(invoke("--json", "report", "lot-hold-reasons").stdout)
    assert len(payload["reasons"]) == 1
    assert payload["reasons"][0]["lots"] == 1


def test_no_hold_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "lot-hold-reasons")
    assert "no held lot is holding any stock" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    written = invoke("report", "lot-hold-reasons", "--csv", "-")
    assert written.stdout.splitlines()[0] == "REASON,LOTS,QUANTITY"
    assert "damaged pallet,1,10" in written.stdout
