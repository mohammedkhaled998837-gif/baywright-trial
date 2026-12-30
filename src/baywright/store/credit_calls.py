"""
Who to ring about the money they are holding, and on what number.

The exposure page says which customers are past their limit; it is read at a desk with the
book in front of it. The call is made from somewhere else, and the two things needed at that
moment are the number and how far over the customer is, not the whole book.

So this is the exposure report narrowed to the customers who are over, with the number from
the partner record and the amount that would bring them back inside. A customer past the
limit with no number is listed too, because that is the call that cannot be made and
somebody has to walk over instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import exposure, partners

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CreditCall:
    """One customer to ring about the money they hold: the number and how far over they are."""

    customer: str
    name: str
    phone: str | None
    open: Money
    limit: Money
    over: Money

    @property
    def ringable(self) -> bool:
        """Whether there is a number to make the call on."""
        return bool(self.phone)


@dataclass(frozen=True, slots=True)
class CreditCallList:
    """Every customer past their limit, the furthest over first."""

    calls: list[CreditCall]

    @property
    def over(self) -> Money:
        """How much money in total is past the limits."""
        total = Money(0)
        for call in self.calls:
            total = total + call.over
        return total

    @property
    def ringable(self) -> int:
        """How many of the calls have a number to make them on."""
        return sum(1 for call in self.calls if call.ringable)


def calls(tx: Transaction) -> CreditCallList:
    """Read the customers past their credit limit, with the number to ring."""
    found = exposure.report(tx, over_only=True)
    numbers = {
        partner.code: partner.phone for partner in partners.list_partners(tx, limit=MAX_ROWS)
    }
    rows: list[CreditCall] = []
    for row in found.customers:
        # The exposure report is read with over_only, so every row here is past a limit it carries.
        limit = row.limit if row.limit is not None else Money(0)
        rows.append(
            CreditCall(
                customer=row.customer,
                name=row.name,
                phone=numbers.get(row.customer),
                open=row.open,
                limit=limit,
                over=Money(row.open.cents - limit.cents),
            )
        )
    rows.sort(key=lambda call: (-call.over.cents, call.customer))
    return CreditCallList(calls=rows)
