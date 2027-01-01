"""How many of each month's bills were argued about.

A dispute list says which bills are being argued about now; it does not say whether arguing is rare
or how the warehouse is doing at billing in a way customers accept. The rate is that measure: a
month where one bill in fifty was disputed is a month that mostly got it right, and a month where
one in five was is a month whose bills arrived as a surprise.

The month is the month the bill's period began in, so the argument sits against the work it came
from rather than the day somebody picked up the phone. Voided bills are left out of both halves: a
cancelled bill is not a bill a customer accepted, and it is not one they argued about either.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import bill_totals
from baywright.store.report_shares import share_of


@dataclass(frozen=True, slots=True)
class DisputeMonth:
    """One month of billing: how many bills, how many disputed, and what they held."""

    month: str
    bills: int
    disputed: int
    held: Money

    @property
    def share(self) -> int:
        """The disputed part of the month's bills, in basis points."""
        if self.bills == 0:
            return 0
        return share_of(self.disputed, self.bills)


def by_month(tx: Transaction) -> list[DisputeMonth]:
    """Every month with a live bill in it, oldest month first."""
    totals = bill_totals.disputes(tx, bill_totals.month)
    return [
        DisputeMonth(month, row.issued, row.affected, Money(row.cents))
        for month, row in sorted(totals.items())
    ]
