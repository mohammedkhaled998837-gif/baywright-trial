"""The lot-hold page dates a hold on the warehouse calendar."""

from __future__ import annotations

from datetime import date

import pytest

from baywright.db.connection import Database
from baywright.store import lot_hold_aging
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def test_a_lot_held_late_in_the_evening_has_been_held_the_warehouse_days(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the hold is one day younger."""
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "wet pallet")
    with database.transaction() as tx:
        tx.execute("UPDATE lot SET hold_at = '2026-03-01T22:30:00.000000+00:00' WHERE code = 'L-1'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        found = lot_hold_aging.report(tx, as_of=date(2026, 3, 5))
    assert found.lots[0].held_on == date(2026, 3, 2)
    assert found.lots[0].days_held == 3
