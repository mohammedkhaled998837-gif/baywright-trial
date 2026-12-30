"""Bills that were paid more than they came to.

Money taken for a bill beyond its total is money the warehouse owes back, and it is invisible in a
cash total because it looks like a good month. It happens when a payment was entered twice, when a
customer paid an old and a new bill in one transfer and both were recorded against the new one, or
when a credit was written after the payment.

Only live bills are listed: a voided bill's payments belong to whatever replaced it. The overpayment
is what was received less the total, and it is what a refund would be.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing, payments

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class OverpaidBill:
    """One bill paid beyond its total: who paid it, what it came to, and the excess."""

    customer: str
    bill: str
    total: Money
    received: Money

    @property
    def excess(self) -> Money:
        """What was taken beyond the bill, which is what a refund would be."""
        return Money(self.received.cents - self.total.cents)


def bills(tx: Transaction) -> list[OverpaidBill]:
    """Every live bill paid more than it came to, the largest excess first."""
    owners: dict[str, tuple[str, str, int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        owners[invoice.id] = (customer, invoice.number, invoice.total.cents)
    received: dict[str, int] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        if payment.invoice_id not in owners:
            continue
        received[payment.invoice_id] = received.get(payment.invoice_id, 0) + payment.amount.cents
    found = [
        OverpaidBill(
            customer=owners[invoice_id][0],
            bill=owners[invoice_id][1],
            total=Money(owners[invoice_id][2]),
            received=Money(cents),
        )
        for invoice_id, cents in received.items()
        if cents > owners[invoice_id][2]
    ]
    return sorted(found, key=lambda row: (-row.excess.cents, row.bill))


def money(tx: Transaction) -> Money:
    """What all the overpayments come to together."""
    return Money(sum(row.excess.cents for row in bills(tx)))
