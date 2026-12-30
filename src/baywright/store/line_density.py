"""How much detail a bill carries: the lines behind each customer's money.

A bill with forty lines and a bill with two can charge the same money, and the first one costs far
more to produce, to check and to argue about: every line is a charge somebody can question, and a
customer with a hundred small charges on every bill is a customer whose bills are always in
dispute. The lines are on the record - one per charge - so the count and the money are both there
and nothing divides one by the other.

The average is money per line rather than lines per bill, because a bill with many tiny lines and
a bill with many large ones are different problems and only the first is a detail problem. A
customer with no line at all cannot happen - a bill with nothing behind it is refused - so every
row on this page has at least one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class LineDensity:
    """One customer's bills, the lines they carry, and what a line is worth."""

    customer: str
    bills: int
    lines: int
    charged: Money

    @property
    def per_line(self) -> Money:
        """What one line on this customer's bills is worth on average."""
        if self.lines == 0:
            return Money(0)
        return Money(self.charged.cents).scaled(
            numerator=1, denominator=self.lines, rounding=Rounding.HALF_UP
        )


def _line_counts(tx: Transaction) -> dict[str, int]:
    """How many lines each bill carries, by the bill's id."""
    rows = tx.query_all(
        "SELECT invoice_id, COUNT(*) AS lines FROM invoice_line GROUP BY invoice_id"
    )
    return {str(row["invoice_id"]): int(row["lines"]) for row in rows}


def by_customer(tx: Transaction) -> list[LineDensity]:
    """Every customer with a live bill, the most lines first."""
    counts = _line_counts(tx)
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        row = running.setdefault(invoice.customer_code or "", [0, 0, 0])
        row[0] += 1
        row[1] += counts.get(invoice.id, 0)
        row[2] += invoice.subtotal.cents
    found = [
        LineDensity(
            customer=customer,
            bills=counts_by_customer[0],
            lines=counts_by_customer[1],
            charged=Money(counts_by_customer[2]),
        )
        for customer, counts_by_customer in running.items()
    ]
    return sorted(found, key=lambda row: (-row.lines, row.customer))


def book(tx: Transaction) -> Money:
    """What the whole book charges, which the lines are spread over."""
    return sum_money([row.charged for row in by_customer(tx)])
