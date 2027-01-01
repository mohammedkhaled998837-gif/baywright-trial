"""The payments that arrived without a reference.

A payment with a reference can be matched to a bill in a second; one without has to be traced
through the amount, the day and whoever remembers the customer calling. The reference is optional
on the command, so the warehouse's own reconciliation cost is set by how often an operator leaves
it out - and nothing counts that.

The page reads the payments that have no reference at all, with what they were worth and how long
ago they arrived, because an unreferenced payment from this morning is a call to make and one from
three months ago is money that has been sitting in the wrong place. The share is of the money
received, which is how much of the cash cannot be matched without asking.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import payments, warehouse
from baywright.store.history import historical

BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class Unreferenced:
    """One payment that arrived with nothing to match it against."""

    invoice: str
    amount: Money
    paid_on: date
    days: int


@historical
def unreferenced(
    tx: Transaction, *, as_of: date, older_than: int | None = None
) -> list[Unreferenced]:
    """Every payment with no reference, the oldest first.

    ``older_than`` keeps the cash that has sat unmatched for at least that many days, which is the
    list somebody actually works: a payment from this morning is not yet a problem.
    """
    offset = warehouse.offset_hours(tx)
    found = []
    for payment in payments.payments(tx):
        if payment.reference is not None and payment.reference.strip():
            continue
        paid_on = day_of(payment.paid_at, offset_hours=offset)
        days = max(0, (as_of - paid_on).days)
        if older_than is not None and days < older_than:
            continue
        found.append(
            Unreferenced(
                invoice=payment.invoice_number,
                amount=payment.amount,
                paid_on=paid_on,
                days=days,
            )
        )
    return sorted(found, key=lambda row: (-row.days, row.invoice))


@historical
def share(tx: Transaction, *, as_of: date) -> int:
    """The part of the money received that came without a reference, in basis points."""
    whole = sum_money([payment.amount for payment in payments.payments(tx)])
    if whole.cents == 0:
        return 0
    loose = sum_money([row.amount for row in unreferenced(tx, as_of=as_of)])
    return (
        Money(loose.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )
