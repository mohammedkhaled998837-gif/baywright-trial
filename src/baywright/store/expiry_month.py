"""
How many units are due to expire in each month, and what part of the stock that is.

An expiry page lists what is about to go off; it does not say which month will be the expensive
one. A warehouse whose stock expires evenly has a steady write-off, and one whose stock all
expires in the same fortnight has a fortnight to sell it in. The lots carry the day they expire
and the units on them, so the split is arithmetic over rows already on the record.

Only stock that is actually on a shelf counts: a lot that has been picked and shipped is not
going to expire in the warehouse. A lot with no expiry day is not in any month, because there is
no day to put it in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import stock

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class ExpiryMonth:
    """One month of expiries: how many units go off in it and what part of the stock that is."""

    month: str
    lots: int
    units: int


def by_month(tx: Transaction) -> list[tuple[ExpiryMonth, int]]:
    """Each month stock expires in, the soonest first, with its part of the units on hand."""
    running: dict[str, list[int]] = {}
    total = 0
    for on_hand in stock.by_location(tx, limit=MAX_ROWS).values():
        for entry in on_hand:
            units = entry.quantity.milli // 1000
            if units <= 0:
                continue
            total += units
            if entry.expires_at is None:
                continue
            month = f"{entry.expires_at.year:04d}-{entry.expires_at.month:02d}"
            row = running.setdefault(month, [0, 0])
            row[0] += 1
            row[1] += units
    found = [
        ExpiryMonth(month=month, lots=counts[0], units=counts[1])
        for month, counts in sorted(running.items())
    ]
    return [(row, _share_of(row.units, total)) for row in found]


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
