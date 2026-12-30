"""How much of the billed money comes from how few customers.

A book that bills the same total from forty customers and from three is the same number and a
completely different business: the second one loses a third of its revenue the day one contract
ends, and nobody sees it in a total. The money is on the bills already, so the share each
customer carries is arithmetic over what was billed and nothing else.

The share is of the billed money, not of the collected money: a customer who has not paid is
still a customer the warehouse depends on, and mixing the two would hide a concentration behind
a late payment. Voided bills are left out, and a customer with no live bill is not on the page.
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
class CustomerShare:
    """One customer's billed money and the part of the book it is."""

    customer: str
    invoices: int
    billed: Money


def _share_of(part: Money, whole: Money) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole.cents == 0:
        return 0
    return (
        Money(part.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )


def book(tx: Transaction) -> list[CustomerShare]:
    """Every customer with a live bill, the largest share of the book first."""
    running: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        row = running.setdefault(invoice.customer_code or "", [0, 0])
        row[0] += 1
        row[1] += invoice.subtotal.cents
    found = [
        CustomerShare(customer=customer, invoices=counts[0], billed=Money(counts[1]))
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.billed.cents, row.customer))


def billed(tx: Transaction) -> Money:
    """What the whole book charges, which every share is a part of."""
    return sum_money([row.billed for row in book(tx)])


def shares(tx: Transaction) -> list[tuple[CustomerShare, int]]:
    """Each customer's share of the book, largest first, as the row and its basis points."""
    whole = billed(tx)
    return [(row, _share_of(row.billed, whole)) for row in book(tx)]
