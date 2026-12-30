"""What the arguments are holding: the money under dispute, by customer.

A dispute list says which bills are being argued about and for how long; it does not say what the
argument costs to leave open. The money on a disputed bill is not written off and not collected -
it sits in the open balance, counts against the customer's credit and never arrives - so a book
with a few old arguments can look healthy on every other page and be missing the money that would
make it so.

The share is of the money still owed on live bills, because that is the pot a dispute is holding
back. A bill that has been paid down to nothing is not a dispute holding money: the argument may
still be open, and the money is not.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import disputes, invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CustomerDispute:
    """One customer's arguments: how many, what they hold, and the oldest one."""

    customer: str
    disputes: int
    money: Money
    oldest_days: int


def by_customer(tx: Transaction, *, as_of: date) -> list[CustomerDispute]:
    """Every customer with a bill under dispute, the one holding most money first."""
    running: dict[str, list[int]] = {}
    for entry in disputes.disputes(tx, as_of=as_of):
        row = running.setdefault(entry.customer, [0, 0, 0])
        row[0] += 1
        row[1] += entry.open.cents
        row[2] = max(row[2], entry.days_open)
    found = [
        CustomerDispute(
            customer=customer,
            disputes=counts[0],
            money=Money(counts[1]),
            oldest_days=counts[2],
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.money.cents, row.customer))


def owed(tx: Transaction) -> Money:
    """What the live bills still owe, which the disputed money is a share of."""
    return sum_money(
        [
            invoice.total
            for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
            if invoice.voided_at is None
        ]
    )


def share(tx: Transaction, *, as_of: date) -> int:
    """The part of what is owed that sits under dispute, in basis points."""
    whole = owed(tx)
    if whole.cents == 0:
        return 0
    held = sum_money([row.money for row in by_customer(tx, as_of=as_of)])
    return (
        Money(held.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )
