"""How long stock sits: the dwell time behind each month of storage money.

A storage charge prices quantity-days, which is stock times the days it sat. That product hides
the two things it is made of, and they move for different reasons: a month can earn the same money
because a lot of stock sat for a few days or because a little stock sat for months. The charge
carries both - the days it covered and the quantity-days it priced - so the quantity is one
division away and the dwell time is the other.

The dwell is weighted by quantity rather than averaged over charges: a charge for one pallet held
for a year and a charge for a thousand held for a day are not two equal votes, and the plain mean
would call that warehouse slow. Days are the period the charge covered, not the days the stock was
there inside it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import billing

MAX_ROWS: Final[int] = 500
MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class StorageHold:
    """One month of storage charges: how many, how many unit-days, and the dwell behind them."""

    month: str
    charges: int
    quantity_days_milli: int
    quantity_milli: int
    amount: Money

    @property
    def units(self) -> str:
        """The quantity behind the charges, in whole units with the milli part kept."""
        whole, remainder = divmod(self.quantity_milli, MILLI)
        return f"{whole}" if remainder == 0 else f"{whole}.{remainder:03d}".rstrip("0")

    @property
    def unit_days(self) -> str:
        """The unit-days priced, in whole days with the milli part kept."""
        whole, remainder = divmod(self.quantity_days_milli, MILLI)
        return f"{whole}" if remainder == 0 else f"{whole}.{remainder:03d}".rstrip("0")

    @property
    def dwell_days(self) -> int:
        """The quantity-weighted days the stock sat, rounded to whole days."""
        if self.quantity_milli == 0:
            return 0
        return round(self.quantity_days_milli / self.quantity_milli)


def months(tx: Transaction) -> list[StorageHold]:
    """Every month with a storage charge in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for charge in billing.charges(tx, limit=MAX_ROWS):
        month = f"{charge.period_start.year:04d}-{charge.period_start.month:02d}"
        row = running.setdefault(month, [0, 0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_days_milli
        row[2] += round(charge.quantity_days_milli / max(1, charge.days))
        row[3] += charge.amount.cents
    return [
        StorageHold(
            month=month,
            charges=counts[0],
            quantity_days_milli=counts[1],
            quantity_milli=counts[2],
            amount=Money(counts[3]),
        )
        for month, counts in sorted(running.items())
    ]
