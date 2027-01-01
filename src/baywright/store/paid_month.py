"""How much money arrived each month, how many payments carried it, and what an average one was.

A cash page says what came in; it does not say whether it came in as one transfer or as forty
cheques. The two are different businesses: a month of one large transfer is a month that depended on
one customer paying, and a month of forty small ones is a month of collections work that will cost
something to chase. The payments carry the day they arrived, so the count and the average are
arithmetic over rows already on the record.

The month is the month the money arrived in, not the month it was billed for. A payment against an
old bill is cash this month, and that is the number a cash conversation is about.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import payments, warehouse


@dataclass(frozen=True, slots=True)
class PaidMonth:
    """One month of receipts: how many payments arrived and what they came to."""

    month: str
    payments: int
    received: Money

    @property
    def average(self) -> Money:
        """What one payment of that month came to on average."""
        if self.payments == 0:
            return Money(0)
        return Money(self.received.cents).scaled(
            numerator=1, denominator=self.payments, rounding=Rounding.HALF_UP
        )


def by_month(tx: Transaction) -> list[PaidMonth]:
    """Every month with a payment in it, oldest month first."""
    offset = warehouse.offset_hours(tx)
    running: dict[str, list[int]] = {}
    for payment in payments.payments(tx):
        local_day = day_of(payment.paid_at, offset_hours=offset)
        month = f"{local_day.year:04d}-{local_day.month:02d}"
        row = running.setdefault(month, [0, 0])
        row[0] += 1
        row[1] += payment.amount.cents
    return [
        PaidMonth(month=month, payments=counts[0], received=Money(counts[1]))
        for month, counts in sorted(running.items())
    ]


def busiest(tx: Transaction) -> PaidMonth | None:
    """The month that took the most payments in, or nothing if no money arrived."""
    months = by_month(tx)
    if not months:
        return None
    return min(months, key=lambda month: (-month.payments, month.month))
