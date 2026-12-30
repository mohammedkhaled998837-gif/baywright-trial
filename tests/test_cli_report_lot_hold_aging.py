"""`bay report lot-hold-aging`: what stands under a hold and for how long."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
LATER = (TODAY + timedelta(days=12)).isoformat()


def test_a_held_lot_with_stock_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    payload = json.loads(invoke("--json", "report", "lot-hold-aging", "--as-of", LATER).stdout)
    assert payload["lots"] == 1
    row = payload["rows"][0]
    assert row["sku"] == "MILK-1"
    assert row["lot"] == "L-1"
    assert row["quantity"] == "10"
    assert row["days_held"] == 12
    assert row["reason"] == "damaged pallet"
    printed = invoke("report", "lot-hold-aging", "--as-of", LATER)
    assert "1 lots on hold, 10 standing" in printed.stdout


def test_a_lot_on_hold_with_no_stock_is_left_out(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-EMPTY", "--expires", "2027-06-01")
    invoke("lot", "hold", "L-EMPTY", "--reason", "never arrived")
    payload = json.loads(invoke("--json", "report", "lot-hold-aging").stdout)
    assert payload["lots"] == 0
    printed = invoke("report", "lot-hold-aging")
    assert "no held lot is holding any stock" in printed.stdout


def test_a_released_lot_leaves_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    invoke("lot", "release", "L-1")
    payload = json.loads(invoke("--json", "report", "lot-hold-aging").stdout)
    assert payload["lots"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    written = invoke("report", "lot-hold-aging", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,LOT,QUANTITY,HELD ON,DAYS,REASON"
    assert "MILK-1,L-1,10" in written.stdout
