"""The money that arrived each day: how much, from how many payments, and from whom.

The cash report answers a month at a time, which is the right grain for a board and the wrong
one for a Friday: the question a person actually asks is whether the week brought in what the
week was supposed to bring in. This reads the payments themselves, one day at a time, with the
running total so a bad Tuesday is visible before the month closes.

A day with no payment is left out rather than shown as zero. A gap in the list is a day nobody
paid, which reads correctly, and a column of zeros would bury the days that matter.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import payments, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CashDay:
    """One day money arrived, with the running total behind it."""

    day: date
    count: int
    amount: Money
    running: Money
    customers: int


def report(tx: Transaction, *, since: date | None = None) -> list[CashDay]:
    """Every day with a payment in the window, oldest first, with a running total."""
    offset = warehouse.offset_hours(tx)
    per_day: dict[date, dict[str, int]] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        day = day_of(payment.paid_at, offset_hours=offset)
        if since is not None and day < since:
            continue
        bucket = per_day.setdefault(day, {"count": 0, "cents": 0, "customers": 0})
        bucket["count"] += 1
        bucket["cents"] += payment.amount.cents
        bucket["customers"] += 1
    running = 0
    found: list[CashDay] = []
    for day in sorted(per_day):
        bucket = per_day[day]
        running += bucket["cents"]
        found.append(
            CashDay(
                day=day,
                count=bucket["count"],
                amount=Money(bucket["cents"]),
                running=Money(running),
                customers=bucket["customers"],
            )
        )
    return found
