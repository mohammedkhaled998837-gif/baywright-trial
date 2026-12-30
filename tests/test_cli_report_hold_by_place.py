"""`bay report hold-by-place`: where the stock under a hold is standing."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_the_held_stock_is_listed_by_its_shelf(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    payload = json.loads(invoke("--json", "report", "hold-by-place").stdout)
    assert payload["lots"] == 1
    place = payload["places"][0]
    assert place["place"] == "A-01-01"
    assert place["lots"] == 1
    assert place["quantity"] == "10"
    assert payload["quantity"] == "10"
    printed = invoke("report", "hold-by-place")
    assert "1 held lots in 1 places, 10 held" in printed.stdout


def test_a_released_lot_is_not_held_any_more(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    invoke("lot", "release", "L-1")
    printed = invoke("report", "hold-by-place")
    assert "nothing is on hold" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    written = invoke("report", "hold-by-place", "--csv", "-")
    assert written.stdout.splitlines()[0] == "PLACE,LOTS,QUANTITY"
    assert "A-01-01,1,10" in written.stdout
