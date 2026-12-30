"""Which rate each month's charges were actually priced at.

A tariff is meant to price a period at the rate in force on its first day, so a month priced at
one rate is a month that followed the rule. A month priced at two is a month where something
else happened - a rate set mid-period, a re-run after a change, a second kind of location
priced differently - and the charge copies the rate it used, so the evidence is on the charge
itself rather than in the tariff's history.

So this reads the rate off every charge and gathers it by month and by kind. It does not
recompute what the charge should have been: a tiered tariff is priced by blocks, and a page
that divided the money by the quantity would disagree with the bill it is checking. The lowest
and highest rate on the month are the two numbers that need no arithmetic at all.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import billing, handling

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class RateMonth:
    """One month of one kind of charge: how many, at which lowest and highest rate."""

    month: str
    kind: str
    charges: int
    lowest_cents: int
    highest_cents: int
    amount: Money

    @property
    def spread(self) -> int:
        """How far apart the cheapest and dearest rate on the month are, in cents."""
        return self.highest_cents - self.lowest_cents


def _month_of(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def months(tx: Transaction) -> list[RateMonth]:
    """Every month with a charge in it, by kind, oldest month first."""
    running: dict[tuple[str, str], list[int]] = {}
    for charge in billing.charges(tx, limit=MAX_ROWS):
        key = (_month_of(charge.period_start.year, charge.period_start.month), "storage")
        row = running.setdefault(key, [0, charge.cents_per_unit_day, charge.cents_per_unit_day, 0])
        row[0] += 1
        row[1] = min(row[1], charge.cents_per_unit_day)
        row[2] = max(row[2], charge.cents_per_unit_day)
        row[3] += charge.amount.cents
    for handled in handling.charges(tx, limit=MAX_ROWS):
        kind = str(handled.document_kind.value)
        key = (_month_of(handled.period_start.year, handled.period_start.month), kind)
        row = running.setdefault(key, [0, handled.cents_per_unit, handled.cents_per_unit, 0])
        row[0] += 1
        row[1] = min(row[1], handled.cents_per_unit)
        row[2] = max(row[2], handled.cents_per_unit)
        row[3] += handled.amount.cents
    return [
        RateMonth(
            month=month,
            kind=kind,
            charges=counts[0],
            lowest_cents=counts[1],
            highest_cents=counts[2],
            amount=Money(counts[3]),
        )
        for (month, kind), counts in sorted(running.items())
    ]


def drifting(tx: Transaction) -> list[RateMonth]:
    """Only the months that were priced at more than one rate."""
    return [row for row in months(tx) if row.spread > 0]
