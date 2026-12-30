"""Payments recorded without a reference, which are the ones nobody can match to a bank line.

A payment with a reference can be found again in the bank statement and argued about with the
customer; a payment without one is money that arrived and cannot be proved to have arrived from
anybody. The payment carries the reference it was recorded with, so the list of the ones with
nothing is a read of rows already on the record, and it is the list a reconciliation starts from.

A reference of spaces counts as none, because a space is not something a bank statement will match.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import payments

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class Unreferenced:
    """One payment nobody can match: the bill it paid and what it came to."""

    invoice: str
    amount: Money
    paid_at: str


def missing(tx: Transaction) -> list[Unreferenced]:
    """Every payment with no reference on it, the largest first."""
    found = [
        Unreferenced(
            invoice=payment.invoice_number,
            amount=payment.amount,
            paid_at=payment.paid_at.isoformat(),
        )
        for payment in payments.payments(tx, limit=MAX_ROWS)
        if not (payment.reference or "").strip()
    ]
    return sorted(found, key=lambda row: (-row.amount.cents, row.invoice))


def money(tx: Transaction) -> Money:
    """What all the unreferenced payments come to together."""
    return Money(sum(row.amount.cents for row in missing(tx)))
