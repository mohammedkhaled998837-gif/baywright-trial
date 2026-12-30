"""`bay report pick-lag`: how long an order waited to be picked."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_an_open_order_still_waiting_is_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "pick-lag").stdout)
    assert payload["waiting"] == 1
    order = payload["orders"][0]
    assert order["number"] == "SO-1"
    assert order["picked_at"] is None
    printed = invoke("report", "pick-lag")
    assert "1 opened orders, 1 still waiting to be picked" in printed.stdout


def test_a_picked_order_has_its_wait(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    payload = json.loads(invoke("--json", "report", "pick-lag").stdout)
    assert payload["waiting"] == 0
    order = payload["orders"][0]
    assert order["picked_at"] is not None
    assert order["minutes"] >= 0


def test_a_draft_order_is_not_opened(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    payload = json.loads(invoke("--json", "report", "pick-lag").stdout)
    assert [order["number"] for order in payload["orders"]] == ["SO-1"]


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "pick-lag", "--csv", "-")
    assert written.stdout.splitlines()[0] == "ORDER,OPENED,PICKED,MINUTES"
    assert written.stdout.splitlines()[1].startswith("SO-1,")


def test_no_order_at_all_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "pick-lag")
    assert "no order has been opened yet" in printed.stdout
