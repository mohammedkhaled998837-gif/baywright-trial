"""
Bills that were paid in more than one payment, and how long the paying took.

A paid-bills page says a bill was settled; it does not say whether it took one transfer or six.
A bill paid in six parts is a customer paying what they can when they can, which is a credit
risk nobody recorded as one, and the last payment is the day the bill was really paid. The
payments carry the bill and the day they arrived, so both numbers are arithmetic over rows
already on the record.

A voided bill is left out: it was billed and unsaid, so the payments against it belong to
whatever happened next. The days are measured from the first payment to the last, because that
is how long the money took to arrive once it started.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing, payments

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SplitBill:
    """One bill paid in parts: how many payments and how many days they took."""

    customer: str
    bill: str
    parts: int
    days: int
    received: Money


def bills(tx: Transaction) -> list[SplitBill]:
    """Every live bill paid in more than one payment, the one that took longest first."""
    owners: dict[str, tuple[str, str]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        owners[invoice.id] = (customer, invoice.number)
    running: dict[str, list[int]] = {}
    for payment in payments.payments(tx, limit=MAX_ROWS):
        if payment.invoice_id not in owners:
            continue
        row = running.setdefault(payment.invoice_id, [0, 0, 0])
        row[0] += 1
        row[1] += payment.amount.cents
        stamp = int(payment.paid_at.timestamp())
        row[2] = stamp if row[2] == 0 else min(row[2], stamp)
    found: list[SplitBill] = []
    for invoice_id, counts in running.items():
        if counts[0] < 2:
            continue
        customer, number = owners[invoice_id]
        found.append(
            SplitBill(
                customer=customer,
                bill=number,
                parts=counts[0],
                days=counts[2] // 86_400,
                received=Money(counts[1]),
            )
        )
    return sorted(found, key=lambda row: (-row.parts, -row.received.cents, row.bill))
