"""How a customer pays: in how many pieces, and how big each one is.

A customer who settles a bill with one transfer and a customer who sends eleven small ones have
paid the same money and cost very different amounts to reconcile: every payment is a line to match
against a bill, a query when it does not match, and a phone call when it lands without a
reference. The payments are on the record, so the count and the money are both there and nothing
divides one by the other.

The measure is payments per bill rather than per customer, because a customer with many bills and
many payments may be paying each one cleanly, and a customer with two bills and eleven payments is
not. A customer with no payment is left out: the question here is how they pay, not whether.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing, payments

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class PaymentSize:
    """One customer's payments: how many, against how many bills, and what each was worth."""

    customer: str
    payments: int
    bills: int
    paid: Money

    @property
    def average(self) -> Money:
        """What one payment was worth on average."""
        if self.payments == 0:
            return Money(0)
        return Money(self.paid.cents).scaled(
            numerator=1, denominator=self.payments, rounding=Rounding.HALF_UP
        )

    @property
    def per_bill(self) -> int:
        """How many payments a bill took on average, rounded to a whole number of them."""
        return 0 if self.bills == 0 else round(self.payments / self.bills)

    @property
    def per_piece(self) -> int:
        """The payments per bill as a whole number, used for ordering the page."""
        return self.per_bill


def by_customer(tx: Transaction) -> list[PaymentSize]:
    """Every customer who has paid something, the one paying in most pieces first."""
    running: dict[str, list[int]] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        row = running.setdefault(payment.invoice_number, [0, 0])
        row[0] += 1
        row[1] += payment.amount.cents
    customers = _customers(tx)
    found: dict[str, PaymentSize] = {}
    for number, counts in running.items():
        customer = customers.get(number, "")
        existing = found.get(customer)
        if existing is None:
            found[customer] = PaymentSize(
                customer=customer, payments=counts[0], bills=1, paid=Money(counts[1])
            )
        else:
            found[customer] = PaymentSize(
                customer=customer,
                payments=existing.payments + counts[0],
                bills=existing.bills + 1,
                paid=Money(existing.paid.cents + counts[1]),
            )
    return sorted(found.values(), key=lambda row: (-row.per_piece, row.customer))


def _customers(tx: Transaction) -> dict[str, str]:
    """Each bill's number against the customer it belongs to."""
    return {
        invoice.number: invoice.customer_code or ""
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
    }
