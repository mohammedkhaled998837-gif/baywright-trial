"""`bay report pack-lag`: how long a picked order waited to be packed."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_picked_order_still_waiting_is_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    payload = json.loads(invoke("--json", "report", "pack-lag").stdout)
    assert payload["waiting"] == 1
    order = payload["orders"][0]
    assert order["number"] == "SO-1"
    assert order["packed_at"] is None
    assert order["minutes"] is None
    printed = invoke("report", "pack-lag")
    assert "1 picked orders, 1 still waiting to be packed" in printed.stdout


def test_a_packed_order_has_its_wait(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    payload = json.loads(invoke("--json", "report", "pack-lag").stdout)
    assert payload["waiting"] == 0
    order = payload["orders"][0]
    assert order["packed_at"] is not None
    assert order["minutes"] >= 0
    assert payload["longest"] >= 0


def test_nothing_picked_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "pack-lag")
    assert "no order has been picked yet" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    written = invoke("report", "pack-lag", "--csv", "-")
    assert written.stdout.splitlines()[0] == "ORDER,PICKED,PACKED,MINUTES"
    assert written.stdout.splitlines()[1].startswith("SO-1,")
