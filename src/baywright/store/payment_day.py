"""Which day of the week the money arrives on.

Cash timing is not only how many days a customer takes: it is which days the money lands on. A
book whose payments arrive on Fridays leaves the warehouse financing the weekend, and a book whose
payments arrive on Mondays starts every week with the money already in. The payments carry the day
they were received, so the weekday is one lookup away and nothing counts it.

The share is of the money received, not of the count of payments, because one large transfer and
forty small ones on the same day are the same day of the week and not the same money. Days with no
payment at all are left off the page rather than shown as zero, which would make a quiet Sunday
look like a day the warehouse did something wrong.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import payments

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000
DAYS: Final[tuple[str, ...]] = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


@dataclass(frozen=True, slots=True)
class DayMoney:
    """One weekday, what arrived on it, and its part of the money received."""

    day: str
    payments: int
    amount: Money


def by_day(tx: Transaction) -> list[tuple[DayMoney, int]]:
    """Each weekday with money on it, Monday first, with its part of the money received."""
    running: dict[str, list[int]] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        day = DAYS[payment.paid_at.weekday()]
        row = running.setdefault(day, [0, 0])
        row[0] += 1
        row[1] += payment.amount.cents
    whole = sum_money([Money(counts[1]) for counts in running.values()])
    found = [
        DayMoney(day=day, payments=counts[0], amount=Money(counts[1]))
        for day, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: DAYS.index(row.day))
    return [(row, _share_of(row.amount, whole)) for row in ranked]


def _share_of(part: Money, whole: Money) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole.cents == 0:
        return 0
    return (
        Money(part.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )
