"""How many of each month's bills were argued about.

A dispute list says which bills are being argued about now; it does not say whether arguing is rare
or how the warehouse is doing at billing in a way customers accept. The rate is that measure: a
month where one bill in fifty was disputed is a month that mostly got it right, and a month where
one in five was is a month whose bills arrived as a surprise.

The month is the month the bill's period ended in, so the argument sits against the work it came
from rather than the day somebody picked up the phone. Voided bills are left out of both halves: a
cancelled bill is not a bill a customer accepted, and it is not one they argued about either.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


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
        return round(self.disputed * BASIS_POINTS / self.bills)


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
        DisputeMonth(month=month, bills=counts[0], disputed=counts[1], held=Money(counts[2]))
        for month, counts in sorted(running.items())
    ]
