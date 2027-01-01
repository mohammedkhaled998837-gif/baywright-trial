"""What each customer paid in each month, and what an average payment came to.

A collections page gives the money a customer has paid altogether and a cash page gives the month
for the whole book; neither can answer the question a credit controller asks first, which is whether
a particular customer is paying steadily or in one lump after a fight. The payments carry the day
they arrived, and the bill they were paid against carries the customer, so the split is arithmetic
over rows already on the record.

The month is the month the money arrived in, not the month it was billed for: a payment against an
old bill is money this month, and that is the number a cash conversation is about.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing, payments, warehouse


@dataclass(frozen=True, slots=True)
class CustomerMonth:
    """One customer in one month: how many payments arrived and what they came to."""

    customer: str
    month: str
    payments: int
    received: Money

    @property
    def average(self) -> Money:
        """What one of those payments came to on average."""
        if self.payments == 0:
            return Money(0)
        return Money(self.received.cents).scaled(
            numerator=1, denominator=self.payments, rounding=Rounding.HALF_UP
        )


def by_customer(tx: Transaction) -> list[CustomerMonth]:
    """Each customer's months with a payment in them, the biggest month first."""
    owners = {
        invoice.id: invoice.customer_code or invoice.customer_id or "unknown"
        for invoice in invoicing.list_invoices(tx)
    }
    offset = warehouse.offset_hours(tx)
    running: dict[tuple[str, str], list[int]] = {}
    for payment in payments.payments(tx):
        customer = owners.get(payment.invoice_id, "unknown")
        local_day = day_of(payment.paid_at, offset_hours=offset)
        month = f"{local_day.year:04d}-{local_day.month:02d}"
        row = running.setdefault((customer, month), [0, 0])
        row[0] += 1
        row[1] += payment.amount.cents
    found = [
        CustomerMonth(customer=customer, month=month, payments=counts[0], received=Money(counts[1]))
        for (customer, month), counts in running.items()
    ]
    return sorted(found, key=lambda row: (row.customer, -row.received.cents, row.month))
