"""Whether each bill still adds up to the charges it says it carries.

A bill is written once and never edited, so the arithmetic on it was done on the day it was
issued and nothing has re-checked it since. That is the right design and it leaves one
question open: does the number the customer was sent still equal the lines behind it? A
subtotal that disagrees with its own lines, a tax that is not the rate on the bill, a total
that is not the two added up - each of those is a bill that cannot be reconciled from its
own page, and the customer is the one who finds out.

So this reads every live bill back and checks the three sums the bill states against the
lines it carries. A voided bill is left out: it is not money anyone owes, and a cancelled
bill disagreeing with itself is not a thing to fix.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_BILLS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class BillCheck:
    """One bill, the sums it states, and the sum of the lines it carries."""

    number: str
    customer: str
    lines: int
    lines_total: Money
    subtotal: Money
    tax: Money
    total: Money
    tax_basis_points: int

    @property
    def expected_tax(self) -> Money:
        """The tax the bill's own rate puts on its own subtotal."""
        return self.subtotal.scaled(
            numerator=self.tax_basis_points, denominator=BASIS_POINTS, rounding=Rounding.HALF_UP
        )

    @property
    def expected_total(self) -> Money:
        """What the bill comes to when its two halves are added up."""
        return Money(self.subtotal.cents + self.tax.cents)

    @property
    def disagrees(self) -> bool:
        """Whether any of the three sums is off, or the bill carries no lines at all."""
        return (
            self.lines == 0
            or self.lines_total.cents != self.subtotal.cents
            or self.tax.cents != self.expected_tax.cents
            or self.total.cents != self.expected_total.cents
        )

    @property
    def reasons(self) -> str:
        """What is wrong with the bill, in the order the bill states it."""
        found: list[str] = []
        if self.lines == 0:
            found.append("no lines")
        if self.lines_total.cents != self.subtotal.cents:
            found.append("subtotal")
        if self.tax.cents != self.expected_tax.cents:
            found.append("tax")
        if self.total.cents != self.expected_total.cents:
            found.append("total")
        return ",".join(found) if found else "adds up"


def _line_totals(tx: Transaction) -> dict[str, list[int]]:
    """Each bill's lines added up, by the bill they belong to."""
    rows = tx.query_all(
        "SELECT invoice_id, SUM(amount_cents) AS cents, COUNT(*) AS lines "
        "FROM invoice_line GROUP BY invoice_id"
    )
    return {str(row["invoice_id"]): [int(row["cents"]), int(row["lines"])] for row in rows}


def bills(tx: Transaction) -> list[BillCheck]:
    """Every live bill checked against its own lines, newest period first."""
    totals = _line_totals(tx)
    found: list[BillCheck] = []
    for invoice in invoicing.list_invoices(tx, limit=MAX_BILLS):
        if invoice.voided_at is not None:
            continue
        cents, lines = totals.get(invoice.id, [0, 0])
        found.append(
            BillCheck(
                number=invoice.number,
                customer=invoice.customer_code or "",
                lines=lines,
                lines_total=Money(cents),
                subtotal=invoice.subtotal,
                tax=invoice.tax,
                total=invoice.total,
                tax_basis_points=invoice.tax_basis_points,
            )
        )
    return found


def disagreements(tx: Transaction) -> list[BillCheck]:
    """Only the bills that do not add up."""
    return [bill for bill in bills(tx) if bill.disagrees]
