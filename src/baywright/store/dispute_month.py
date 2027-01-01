"""How many bills each month ended up disputed, and what money the arguments held back.

A dispute total says what is being argued over now; it does not say when the arguments started, and
a month that produced a fifth of its bills disputed is a month whose work was wrong in a way the
customers noticed. The month is the month the billed period began in, which is when the work being
argued about happened, so a run that priced the wrong days shows up in the month it priced rather
than the month the argument arrived.

The share is of the bills issued for that month. A voided bill is not counted at all: the argument
was settled by unsaying the bill, and counting it would show a problem bigger than the book has.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import bill_totals
from baywright.store.report_shares import share_of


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
        return share_of(self.disputed, self.issued)


def by_month(tx: Transaction) -> list[DisputeMonth]:
    """Every month with a live bill in it, oldest month first."""
    totals = bill_totals.disputes(tx, bill_totals.month)
    return [
        DisputeMonth(month, row.issued, row.affected, Money(row.cents))
        for month, row in sorted(totals.items())
    ]
