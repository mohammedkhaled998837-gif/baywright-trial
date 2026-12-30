"""The single charges that carry the money on a bill.

A bill of forty small lines and a bill of one large line and thirty-nine small ones look the
same in a revenue report. They are not the same bill: the second one is one charge the
customer will argue about, and it is the line that decides whether the month is paid. The
lines are on the record already - one per charge, with the amount - and nothing ranks them.

So this reads the lines across every live bill and keeps the largest, with the share of the
bill each one carries. A line that is most of its bill is the one to check before the bill is
sent, and the customer's question will be about it whether or not anybody looked first.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding

MAX_LINES: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000

BIGGEST: Final[str] = (
    "SELECT bill.number AS number, COALESCE(partner.code, '') AS customer, "
    "line.source AS source, line.amount_cents AS cents, bill.subtotal_cents AS subtotal "
    "FROM invoice_line line "
    "JOIN invoice bill ON bill.id = line.invoice_id "
    "LEFT JOIN partner ON partner.id = bill.customer_id "
    "WHERE bill.voided_at IS NULL "
    "ORDER BY line.amount_cents DESC, bill.number, line.source_id LIMIT ?"
)


@dataclass(frozen=True, slots=True)
class BigLine:
    """One charge, the bill it sits on, and the part of that bill it is."""

    invoice: str
    customer: str
    kind: str
    amount: Money
    subtotal: Money

    @property
    def share(self) -> int:
        """The part of the bill this one line is, in basis points."""
        if self.subtotal.cents == 0:
            return 0
        return (
            Money(self.amount.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.subtotal.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def largest(tx: Transaction, *, limit: int = 10) -> list[BigLine]:
    """The largest single lines across the live bills, the biggest first."""
    rows = tx.query_all(BIGGEST, (max(1, min(limit, MAX_LINES)),))
    return [
        BigLine(
            invoice=str(row["number"]),
            customer=str(row["customer"]),
            kind=str(row["source"]),
            amount=Money(int(row["cents"])),
            subtotal=Money(int(row["subtotal"])),
        )
        for row in rows
    ]


def dominated(tx: Transaction, *, share: int = 5_000, limit: int = MAX_LINES) -> list[BigLine]:
    """The lines that are most of their bill, by the share they carry."""
    return [line for line in largest(tx, limit=limit) if line.share >= share]
