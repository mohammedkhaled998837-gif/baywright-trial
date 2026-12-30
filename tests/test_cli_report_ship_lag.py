"""`bay report ship-lag`: how long a packed order waited to leave."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_packed_order_still_here_is_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    payload = json.loads(invoke("--json", "report", "ship-lag").stdout)
    assert payload["waiting"] == 1
    order = payload["orders"][0]
    assert order["number"] == "SO-1"
    assert order["shipped_at"] is None
    printed = invoke("report", "ship-lag")
    assert "1 packed orders, 1 still waiting to leave" in printed.stdout


def test_a_shipped_order_has_its_wait(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")
    payload = json.loads(invoke("--json", "report", "ship-lag").stdout)
    assert payload["waiting"] == 0
    order = payload["orders"][0]
    assert order["shipped_at"] is not None
    assert order["minutes"] >= 0


def test_nothing_packed_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "ship-lag")
    assert "no order has been packed yet" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    written = invoke("report", "ship-lag", "--csv", "-")
    assert written.stdout.splitlines()[0] == "ORDER,PACKED,SHIPPED,MINUTES"
    assert written.stdout.splitlines()[1].startswith("SO-1,")
