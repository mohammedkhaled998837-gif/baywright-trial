"""`bay report pick-short`: open orders that cannot be picked in full."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_pickable_order_is_not_short(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "pick-short").stdout)
    assert payload["checked"] == 1
    assert payload["orders"] == []
    printed = invoke("report", "pick-short")
    assert "every one of the 1 open orders can be picked in full" in printed.stdout


def test_an_order_whose_stock_is_off_the_pick_face_is_short(
    invoke: Invoke, database: Database
) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "report", "pick-short").stdout)
    order = payload["orders"][0]
    assert order["number"] == "SO-1"
    assert order["customer"] == "CUS-1"
    assert order["short_lines"] == 1
    assert order["missing"] == "4"
    printed = invoke("report", "pick-short")
    assert "1 orders short on 1 lines, 4 missing" in printed.stdout


def test_an_order_with_no_lines_is_not_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    payload = json.loads(invoke("--json", "report", "pick-short").stdout)
    assert payload["checked"] == 1


def test_a_draft_order_is_checked(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "50")
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "report", "pick-short").stdout)
    assert payload["checked"] == 2
    numbers = [order["number"] for order in payload["orders"]]
    assert numbers == ["SO-2", "SO-1"]


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    written = invoke("report", "pick-short", "--csv", "-")
    assert written.stdout.splitlines()[0] == "ORDER,CUSTOMER,STATUS,LINES,SHORT LINES,MISSING"
    assert "SO-1" in written.stdout


def test_a_shipped_order_is_not_checked(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "2")
    with database.transaction() as tx:
        tx.execute("UPDATE outbound_order SET status = 'shipped' WHERE number = 'SO-2'")
    payload = json.loads(invoke("--json", "report", "pick-short").stdout)
    assert payload["checked"] == 1
    assert payload["orders"] == []
