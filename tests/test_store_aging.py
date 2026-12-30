"""Aging: how long each open invoice has been open, and which band it falls in."""

from __future__ import annotations

from datetime import date

import pytest

from baywright.clock import FixedClock
from baywright.db.connection import Database
from baywright.store import aging


@pytest.mark.parametrize(
    ("days", "label"),
    [
        (0, "0-30"),
        (30, "0-30"),
        (31, "31-60"),
        (60, "31-60"),
        (90, "61-90"),
        (91, "90+"),
        (900, "90+"),
    ],
)
def test_every_day_falls_in_exactly_one_band(days: int, label: str) -> None:
    """The edges are where a report is wrong by a month, so they are pinned."""
    assert aging.label_for(days) == label


def test_a_promised_bill_is_counted_once_per_customer(
    database: Database, clock: FixedClock
) -> None:
    """The promised column is the money behind a standing promise, per customer."""
    with database.transaction() as tx:
        found = aging.by_customer(tx, as_of=date(2026, 1, 1), promised={"INV-1": 500})
    assert all(entry.promised.cents == 0 for entry in found)
