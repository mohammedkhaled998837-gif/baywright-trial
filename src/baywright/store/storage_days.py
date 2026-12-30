"""What the storage money was actually for: unit-days, and what one costs.

A storage bill is quantity-days times a rate, and the total hides which of the two moved. A
month that earns more because the warehouse filled up and a month that earns more because the
rate went up are the same line on a revenue page and completely different news. Both numbers
are on every charge already - the unit-days it priced and the money it came to - and nothing
puts them side by side.

The yield is money per thousand unit-days rather than per unit-day, because a cent per unit-day
is a rate a tariff states and the money a month actually collected is not: a month priced at one
rate and a month priced at another land on the same scale, and the difference is the rate change
and nothing else.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import billing

MAX_ROWS: Final[int] = 500
MILLI: Final[int] = 1000
PER_YIELD: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class StorageMonth:
    """One month of storage charges: how many unit-days, and what they earned."""

    month: str
    charges: int
    quantity_days_milli: int
    amount: Money

    @property
    def quantity_days(self) -> str:
        """The unit-days priced, in whole days with the milli part kept when there is one."""
        whole, remainder = divmod(self.quantity_days_milli, MILLI)
        return f"{whole}" if remainder == 0 else f"{whole}.{remainder:03d}".rstrip("0")

    @property
    def yield_per_thousand(self) -> Money:
        """What a thousand unit-days earned, which compares months priced at different rates."""
        if self.quantity_days_milli == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=PER_YIELD * MILLI,
            denominator=self.quantity_days_milli,
            rounding=Rounding.HALF_UP,
        )


def months(tx: Transaction) -> list[StorageMonth]:
    """Every month with a storage charge in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for charge in billing.charges(tx, limit=MAX_ROWS):
        month = f"{charge.period_start.year:04d}-{charge.period_start.month:02d}"
        row = running.setdefault(month, [0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_days_milli
        row[2] += charge.amount.cents
    return [
        StorageMonth(
            month=month,
            charges=counts[0],
            quantity_days_milli=counts[1],
            amount=Money(counts[2]),
        )
        for month, counts in sorted(running.items())
    ]
