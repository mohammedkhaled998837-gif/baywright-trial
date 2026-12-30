"""Which customers the collected tax comes from.

Tax is collected per bill, and a warehouse handing over a quarter's tax has no way of saying which
customers produced it - which is the first question asked when a rate is queried or a return looks
wrong. The bills carry the customer and the tax, so the split is arithmetic over the same rows the
return is built from.

The share is of the tax collected, not of the money billed, because the two do not move together: a
customer on a lower rate can be a large part of the revenue and a small part of the tax. A voided
bill collected nothing and is left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerTax:
    """One customer's tax, and its part of the tax collected."""

    customer: str
    bills: int
    tax: Money


def by_customer(tx: Transaction) -> list[tuple[CustomerTax, int]]:
    """Each customer's tax, the largest first, with its part of the tax collected."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        row = running.setdefault(invoice.customer_code or "", [0, 0])
        row[0] += 1
        row[1] += invoice.tax.cents
    whole = sum_money([Money(counts[1]) for counts in running.values()])
    found = [
        CustomerTax(customer=customer, bills=counts[0], tax=Money(counts[1]))
        for customer, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.tax.cents, row.customer))
    return [(row, _share_of(row.tax, whole)) for row in ranked]


def _share_of(part: Money, whole: Money) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole.cents == 0:
        return 0
    return (
        Money(part.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )
