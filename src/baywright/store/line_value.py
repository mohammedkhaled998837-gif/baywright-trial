"""
What an average bill line is worth, by source and by month.

A line count says how much paperwork a month was; it does not say what a line carried. Forty
handling lines at a pound each and one storage line at forty pounds are the same money and a
very different month, and the average line is the number that shows which one it was. The bill
lines carry the source and the money, so the average is arithmetic over rows already on the
record.

A voided bill contributes nothing, because its lines are not owed. The month is the month the
billed period began in, which is when the work happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SourceValue:
    """One source of charge in one month: how many lines and what an average one was worth."""

    month: str
    source: str
    lines: int
    amount: Money

    @property
    def average(self) -> Money:
        """What one line of that source was worth on average."""
        if self.lines == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=1, denominator=self.lines, rounding=Rounding.HALF_UP
        )


def by_source(tx: Transaction) -> list[SourceValue]:
    """Each month and source, oldest month first, the one carrying most money first."""
    rows = invoicing.amounts_by_source(tx, by_month=True)
    found = [
        SourceValue(month=row.bucket, source=row.source, lines=row.lines, amount=row.amount)
        for row in rows
    ]
    return sorted(found, key=lambda row: (row.month, -row.amount.cents, row.source))
