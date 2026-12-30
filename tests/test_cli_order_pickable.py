"""`bay order pickable`: whether an order can be picked from the pick faces."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_an_order_on_a_pick_face_is_ready(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "order", "pickable", "SO-1").stdout)
    assert payload["number"] == "SO-1"
    assert payload["ready"] is True
    assert payload["short"] == 0
    assert payload["lines"][0]["needed"] == "4"
    assert payload["lines"][0]["pickable"] == "10"
    printed = invoke("order", "pickable", "SO-1")
    assert "SO-1 can be picked in full" in printed.stdout


def test_stock_off_a_pick_face_makes_the_order_short(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE location SET kind = 'bulk' WHERE code = 'A-01-01'")
    payload = json.loads(invoke("--json", "order", "pickable", "SO-1").stdout)
    assert payload["ready"] is False
    assert payload["short"] == 1
    assert payload["lines"][0]["pickable"] == "0"
    assert payload["lines"][0]["short"] == "4"
    printed = invoke("order", "pickable", "SO-1")
    assert "SO-1 is short on 1 of 1 lines" in printed.stdout


def test_an_order_with_no_lines_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    printed = invoke("order", "pickable", "SO-2")
    assert "SO-2 has no lines to pick" in printed.stdout


def test_an_unknown_order_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "pickable", "SO-404")
    assert result.exit_code != 0


def test_the_check_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("order", "pickable", "SO-1", "--csv", "-")
    assert written.stdout.splitlines()[0] == "LINE,SKU,NEEDED,PICKABLE,SHORT"
    assert "MILK-1" in written.stdout
