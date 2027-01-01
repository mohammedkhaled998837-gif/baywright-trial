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

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.store import bill_totals
from baywright.store.report_shares import money_share as _share_of


@dataclass(frozen=True, slots=True)
class CustomerShare:
    """One customer's billed money and the part of the book it is."""

    customer: str
    invoices: int
    billed: Money


def book(tx: Transaction) -> list[CustomerShare]:
    """Every customer with a live bill, the largest share of the book first."""
    found = bill_totals.live_by_customer(
        tx, bill_totals.customer_code, lambda bill: bill.subtotal, CustomerShare
    )
    return sorted(found, key=lambda row: (-row.billed.cents, row.customer))


def billed(tx: Transaction) -> Money:
    """What the whole book charges, which every share is a part of."""
    return sum_money([row.billed for row in book(tx)])


def shares(tx: Transaction) -> list[tuple[CustomerShare, int]]:
    """Each customer's share of the book, largest first, as the row and its basis points."""
    whole = billed(tx)
    return [(row, _share_of(row.billed, whole)) for row in book(tx)]
