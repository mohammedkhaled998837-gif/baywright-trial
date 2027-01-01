"""The credit-hold page dates a hold from the warehouse day it started."""

from __future__ import annotations

from datetime import date

import pytest

from baywright.db.connection import Database
from baywright.store import credit_hold_aging
from tests.conftest import Invoke, seed_open_order

pytestmark = pytest.mark.usefixtures("march_book")


def test_a_hold_placed_late_in_the_evening_started_the_next_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is the next day three hours ahead, so the hold is one day younger."""
    seed_open_order(invoke)
    invoke(
        "partner",
        "hold",
        "CUS-1",
        "--reason",
        "over the limit",
        "--review-on",
        "2027-01-01",
    )
    with database.transaction() as tx:
        tx.execute(
            "UPDATE partner SET credit_hold_at = '2026-03-01T22:30:00.000000+00:00'"
            " WHERE code = 'CUS-1'"
        )
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
        found = credit_hold_aging.report(tx, as_of=date(2026, 3, 5))
    assert found.partners[0].held_on == date(2026, 3, 2)
    assert found.partners[0].days_held == 3
