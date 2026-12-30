"""`bay report draft-orders`: the orders still in draft."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_draft_order_is_listed_with_its_lines(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "2")
    payload = json.loads(invoke("--json", "report", "draft-orders").stdout)
    order = payload["orders"][0]
    assert order["number"] == "SO-2"
    assert order["customer"] == "CUS-1"
    assert order["lines"] == 1
    assert payload["lines"] == 1
    assert payload["empty"] == 0
    printed = invoke("report", "draft-orders")
    assert "1 draft orders holding 1 lines" in printed.stdout


def test_a_draft_with_no_lines_is_counted_as_empty(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    payload = json.loads(invoke("--json", "report", "draft-orders").stdout)
    assert payload["empty"] == 1
    assert payload["lines"] == 0


def test_an_open_order_is_not_a_draft(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "draft-orders")
    assert "no order is in draft" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    written = invoke("report", "draft-orders", "--csv", "-")
    assert written.stdout.splitlines()[0] == "ORDER,CUSTOMER,OPENED,DAYS,LINES"
    assert written.stdout.splitlines()[1].startswith("SO-2,CUS-1,")
