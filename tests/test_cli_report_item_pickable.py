"""`bay report item-pickable`: how much of each item a picker can reach."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_stock_on_a_pick_face_is_pickable(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "item-pickable").stdout)
    row = payload["rows"][0]
    assert row["sku"] == "MILK-1"
    assert row["held"] == "10"
    assert row["pickable"] == "10"
    assert row["stuck"] == "0"
    assert row["share"] == 1.0
    assert payload["blocked"] == 0
    printed = invoke("report", "item-pickable")
    assert "1 items holding stock, 0 with none pickable" in printed.stdout


def test_stock_off_a_pick_face_is_stuck(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "report", "item-pickable").stdout)
    row = payload["rows"][0]
    assert row["pickable"] == "0"
    assert row["stuck"] == "10"
    assert payload["blocked"] == 1


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "item-pickable", "--csv", "-")
    assert written.stdout.splitlines()[0] == "SKU,NAME,HELD,PICKABLE,STUCK,SHARE"
    assert "MILK-1" in written.stdout


def test_an_empty_warehouse_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "item-pickable")
    assert "no item holds any stock" in printed.stdout
