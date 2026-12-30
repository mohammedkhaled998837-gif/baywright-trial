"""How many of the bills issued were cancelled, and what they were worth.

A voided bill is work done twice: the charges were priced, the document was produced, the customer
may have received it, and then it was withdrawn. A book with one void a year is a book with a typo
in it; a book where a tenth of the bills are cancelled is a book whose billing run is not being
checked before it goes out, and no page counts the cancelled against the issued.

The month is the month the bill covered, so a month whose bills were mostly cancelled reads as a
month that had to be redone. The money is what the cancelled bills had charged, which is the size
of the mistake rather than the number of them.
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
class VoidMonth:
    """One month of billing: how many bills were issued, how many cancelled, what they charged."""

    month: str
    issued: int
    voided: int
    charged: Money

    @property
    def share(self) -> int:
        """The cancelled part of the month's bills, in basis points."""
        if self.issued == 0:
            return 0
        return round(self.voided * BASIS_POINTS / self.issued)


def by_month(tx: Transaction) -> list[VoidMonth]:
    """Every month with a bill in it, oldest month first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        month = f"{invoice.period_end.year:04d}-{invoice.period_end.month:02d}"
        row = running.setdefault(month, [0, 0, 0])
        row[0] += 1
        if invoice.voided_at is not None:
            row[1] += 1
            row[2] += invoice.total.cents
    return [
        VoidMonth(month=month, issued=counts[0], voided=counts[1], charged=Money(counts[2]))
        for month, counts in sorted(running.items())
    ]
