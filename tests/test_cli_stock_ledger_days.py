"""`bay stock ledger`: a window is a warehouse day, and the rows come out as a sheet."""

from __future__ import annotations

import json
from pathlib import Path

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def a_move_in_the_evening(invoke: Invoke, database: Database) -> None:
    """The seeded delivery, moved at 22:30 on the first of March, three hours ahead of UTC."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE stock_move SET occurred_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE reference_type = 'receipt'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_a_window_holds_the_evening_of_its_own_day(invoke: Invoke, database: Database) -> None:
    """22:30 UTC on the first is already the second three hours ahead, so the second holds it."""
    a_move_in_the_evening(invoke, database)
    asked = invoke(
        "--json",
        "stock",
        "ledger",
        "--item",
        "MILK-1",
        "--from",
        "2026-03-02",
        "--to",
        "2026-03-03",
    )
    assert json.loads(asked.stdout)["count"] == 1


def test_the_utc_day_before_the_window_does_not_hold_it(invoke: Invoke, database: Database) -> None:
    """The window the warehouse did not work is empty, which is the point of counting locally."""
    a_move_in_the_evening(invoke, database)
    asked = invoke(
        "--json",
        "stock",
        "ledger",
        "--item",
        "MILK-1",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-02",
    )
    assert json.loads(asked.stdout)["count"] == 0


def test_the_ledger_writes_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    """The moves go to a file with the same columns the table shows."""
    seed_open_order(invoke)
    target = tmp_path / "ledger.csv"
    result = invoke("stock", "ledger", "--item", "MILK-1", "--csv", str(target))
    assert result.exit_code == 0
    lines = target.read_text().splitlines()
    assert lines[0] == "WHEN,KIND,LOCATION,LOT,QUANTITY,ON HAND"
    assert len(lines) > 1
