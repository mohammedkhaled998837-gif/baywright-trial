"""`bay lot show`: the warehouse day a lot arrived, and the shelf life left against any day."""

from __future__ import annotations

import json

import pytest

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def a_lot_received_in_the_evening(invoke: Invoke, database: Database) -> None:
    """The seeded lot, received at 22:30 on the last of March, three hours ahead of UTC."""
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE lot SET received_at = '2026-03-31T22:30:00.000000+00:00',"
            " expires_at = '2027-01-15T00:00:00.000000+00:00'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")


def test_the_lot_is_dated_on_the_warehouse_day(invoke: Invoke, database: Database) -> None:
    """22:30 UTC on the last of March is already April three hours ahead."""
    a_lot_received_in_the_evening(invoke, database)
    shown = json.loads(invoke("--json", "lot", "show", "L-1", "--as-of", "2026-04-01").stdout)
    assert shown["received_on"] == "2026-04-01"


def test_the_page_says_how_old_the_lot_is_and_what_is_left(
    invoke: Invoke, database: Database
) -> None:
    """Nine days from arrival to a January expiry is a countdown, not two dates to subtract."""
    a_lot_received_in_the_evening(invoke, database)
    shown = json.loads(invoke("--json", "lot", "show", "L-1", "--as-of", "2026-04-10").stdout)
    assert shown["age_days"] == 9
    assert shown["days_left"] == 280
    printed = invoke("lot", "show", "L-1", "--as-of", "2026-04-10")
    assert "9 days old, 280 days of shelf life left" in printed.stdout


def test_a_lot_with_no_expiry_has_nothing_to_count_down(invoke: Invoke, database: Database) -> None:
    """A lot that never expires is aged but not counted down, and the page says so."""
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-3")
    shown = json.loads(invoke("--json", "lot", "show", "L-3", "--as-of", "2026-04-10").stdout)
    assert shown["days_left"] is None
    printed = invoke("lot", "show", "L-3", "--as-of", "2026-04-10")
    assert "no expiry to count down" in printed.stdout
