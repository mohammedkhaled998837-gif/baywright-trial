"""How much of each customer's credit limit is already used.

A limit is a number on a partner record and the money owed is on the bills; the two are only
brought together at the moment a new order is taken, which is the moment it is too late to
plan for. This page puts them side by side for the whole book, so the customer who is one
delivery away from being held is visible before the delivery arrives.

A customer with no limit recorded is not on the page: no limit is not a limit of zero, it is
nobody having decided, and calling that full would be inventing a decision. A limit of zero is
on the page and fully used, because that one was decided.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.spec.enums import PartnerRole
from baywright.store import partners, terms_money

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CreditUse:
    """One customer's limit, what is owed against it, and how much of it is left."""

    customer: str
    name: str
    limit: Money
    open: Money

    @property
    def used(self) -> int:
        """How much of the limit is used, in basis points; over the limit reads above 10000."""
        if self.limit.cents == 0:
            return BASIS_POINTS if self.open.cents > 0 else 0
        return (
            Money(self.open.cents)
            .scaled(numerator=BASIS_POINTS, denominator=self.limit.cents, rounding=Rounding.HALF_UP)
            .cents
        )

    @property
    def headroom(self) -> Money:
        """What is left of the limit; negative when the customer is over it."""
        return Money(self.limit.cents - self.open.cents)


def by_customer(tx: Transaction) -> list[CreditUse]:
    """Every customer with a limit recorded, the fullest first."""
    owed = terms_money.open_by_customer(tx)
    found: list[CreditUse] = []
    for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER, limit=MAX_ROWS):
        if partner.credit_limit is None:
            continue
        counts = owed.get(partner.code)
        found.append(
            CreditUse(
                customer=partner.code,
                name=partner.name,
                limit=partner.credit_limit,
                open=Money(0 if counts is None else counts[1]),
            )
        )
    return sorted(found, key=lambda row: (-row.used, row.customer))


def over_limit(tx: Transaction) -> list[CreditUse]:
    """Only the customers who owe more than their limit allows."""
    return [row for row in by_customer(tx) if row.headroom.cents < 0]
