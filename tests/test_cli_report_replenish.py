"""`bay report replenish`: what to carry forward to the pick face."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_pick_face_that_covers_the_orders_needs_nothing(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "replenish").stdout)
    assert payload["items"] == 0
    printed = invoke("report", "replenish")
    assert "every pick face covers the open orders" in printed.stdout


def test_stock_in_bulk_is_asked_to_come_forward(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "report", "replenish").stdout)
    row = payload["rows"][0]
    assert row["sku"] == "MILK-1"
    assert row["demand"] == "4"
    assert row["pickable"] == "0"
    assert row["move"] == "4"
    assert row["bulk"] == "10"
    assert row["covered"] is True
    assert payload["move"] == "4"
    printed = invoke("report", "replenish")
    assert "1 items to move, 4 in total" in printed.stdout


def test_an_item_with_nothing_in_bulk_is_counted_apart(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'staging' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "report", "replenish").stdout)
    assert payload["blocked"] == 1
    assert payload["rows"][0]["bulk"] == "0"


def test_the_page_can_be_written_as_csv(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    written = invoke("report", "replenish", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,DEMAND,PICKABLE,MOVE,BULK,COVERED"
    assert "MILK-1" in written.stdout


def test_a_shipped_order_asks_for_nothing(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE outbound_order SET status = 'shipped' WHERE number = 'SO-1'")
    payload = json.loads(invoke("--json", "report", "replenish").stdout)
    assert payload["items"] == 0
