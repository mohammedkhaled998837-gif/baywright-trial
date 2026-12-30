"""What part of the tax charged each customer's bills produced.

A tax total says what the warehouse owes the tax authority; it does not say whose sales it came
from.
A customer who is a tenth of the billing and a fifth of the tax is a customer whose goods carry a
different rate, which is either a rule that applies to them or a setting that does not. The bills
carry the customer and the tax, so the share is arithmetic over rows already on the record.

The share is of the tax, not of the billing. A customer billed a great deal at no tax is a real case
and it must not read as a fifth of the tax: that is what this page is for.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerTax:
    """One customer: the tax their bills produced and the part of the whole that is."""

    customer: str
    bills: int
    tax: Money


def by_customer(tx: Transaction) -> list[tuple[CustomerTax, int]]:
    """Each customer with a live bill, the one who produced most tax first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        customer = invoice.customer_code or invoice.customer_id or "unknown"
        row = running.setdefault(customer, [0, 0])
        row[0] += 1
        row[1] += invoice.tax.cents
    whole = sum(counts[1] for counts in running.values())
    found = [
        CustomerTax(customer=customer, bills=counts[0], tax=Money(counts[1]))
        for customer, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.tax.cents, row.customer))
    return [(row, _share_of(row.tax.cents, whole)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
