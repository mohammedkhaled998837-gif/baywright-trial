"""What each customer's bill was changed by after it went out.

A bill is written once and never edited, which is the right design and leaves the changes in
three other places: a fee added after issue, a credit taken off, a write-off giving up on what
was left. Each of those is small on its own and each has its own page, so nobody adds them up
against what the bill actually charged, and the total that matters - what the customer was
billed against what the warehouse ended up collecting - is nobody's page.

The net is fees added minus credits minus write-offs, against the billed money. A customer
whose net is large is a customer whose bills do not survive contact with the work: either the
rate card is wrong for them or the warehouse is charging for things it then takes back, and
both are worth knowing before the next bill goes out.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import credit_notes, fees, invoicing, writeoff

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerAdjustments:
    """One customer's bill, and everything that moved after it went out."""

    customer: str
    billed: Money
    fees: Money
    credits: Money
    written_off: Money

    @property
    def net(self) -> Money:
        """What the changes came to: fees added less credits and write-offs taken off."""
        return Money(self.fees.cents - self.credits.cents - self.written_off.cents)

    @property
    def share(self) -> int:
        """The net change as a part of what the customer was billed, in basis points."""
        if self.billed.cents == 0:
            return 0
        return (
            Money(self.net.cents)
            .scaled(
                numerator=BASIS_POINTS, denominator=self.billed.cents, rounding=Rounding.HALF_UP
            )
            .cents
        )


def _live_bills(tx: Transaction) -> dict[str, tuple[str, Money]]:
    """Each live bill's number, its customer and what it charged, by the number."""
    return {
        invoice.number: (invoice.customer_code or "", invoice.subtotal)
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None
    }


def by_customer(tx: Transaction) -> list[CustomerAdjustments]:
    """Every customer with a live bill, the largest net change first.

    A change against a bill that is not in the live list is left out: a voided bill is not
    money anyone owes, so a fee or a credit on it changed nothing that counts.
    """
    bills = _live_bills(tx)
    running: dict[str, list[int]] = {
        customer: [billed.cents, 0, 0, 0] for customer, billed in bills.values()
    }
    for fee in fees.fees(tx, limit=MAX_ROWS):
        known = bills.get(fee.invoice_number)
        if known is not None:
            running[known[0]][1] += fee.amount.cents
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        known = bills.get(credit.invoice_number)
        if known is not None:
            running[known[0]][2] += credit.amount.cents
    for given_up in writeoff.writeoffs(tx, limit=MAX_ROWS):
        known = bills.get(given_up.invoice_number)
        if known is not None:
            running[known[0]][3] += given_up.amount.cents
    found = [
        CustomerAdjustments(
            customer=customer,
            billed=Money(counts[0]),
            fees=Money(counts[1]),
            credits=Money(counts[2]),
            written_off=Money(counts[3]),
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-abs(row.net.cents), row.customer))


def net(tx: Transaction) -> Money:
    """What every change came to across the book."""
    return sum_money([row.net for row in by_customer(tx)])
