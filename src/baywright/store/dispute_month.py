"""How many bills each month ended up disputed, and what money the arguments held back.

A dispute total says what is being argued over now; it does not say when the arguments started, and
a month that produced a fifth of its bills disputed is a month whose work was wrong in a way the
customers noticed. The month is the month the billed period ended in, which is when the work being
argued about happened, so a run that priced the wrong days shows up in the month it priced rather
than the month the argument arrived.

The share is of the bills issued for that month. A voided bill is not counted at all: the argument
was settled by unsaying the bill, and counting it would show a problem bigger than the book has.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class DisputeMonth:
    """One month of billing: how many bills, how many were disputed, and what that held back."""

    month: str
    issued: int
    disputed: int
    held: Money

    @property
    def share_basis_points(self) -> int:
        """The disputed bills as a part of the ones issued that month."""
        if self.issued == 0:
            return 0
        return (
            Money(self.disputed)
            .scaled(numerator=BASIS_POINTS, denominator=self.issued, rounding=Rounding.HALF_UP)
            .cents
        )


def by_month(tx: Transaction) -> list[DisputeMonth]:
    """Every month with a live bill in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        row = running.setdefault(month, [0, 0, 0])
        row[0] += 1
        if invoice.disputed_at is not None:
            row[1] += 1
            row[2] += invoice.total.cents
    return [
        DisputeMonth(month=month, issued=counts[0], disputed=counts[1], held=Money(counts[2]))
        for month, counts in sorted(running.items())
    ]
