"""What the credit notes were for, and which reason costs the most.

A credit note is money the warehouse decided not to collect, and the reason on it is the only
place the decision is explained. Listed one by one they are a pile of small amounts; added up
by reason they are a bill for something: damage in one aisle, a rate that was quoted wrong, a
customer who is charged for the same pallet twice. The reasons are written by an operator in
their own words, so two spellings of one reason are two rows here - which is the honest
answer, because a page that guessed which words mean the same thing would be inventing a
taxonomy nobody agreed to.

The share is against the money billed by the bills still standing, because a credit against a
voided bill is not money the warehouse gave up - the bill it argues with never counted.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import balance, credit_notes, invoicing

BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class CreditReason:
    """One reason a credit was given, with what it has cost so far."""

    reason: str
    notes: int
    amount: Money

    @property
    def average(self) -> Money:
        """What one note under this reason comes to."""
        if self.notes == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=1, denominator=self.notes, rounding=Rounding.HALF_UP
        )


def by_reason(tx: Transaction) -> list[CreditReason]:
    """Every reason a credit has been given for, the most expensive first."""
    running: dict[str, list[int]] = {}
    live = {i.id for i in invoicing.list_invoices(tx) if i.voided_at is None}
    for credit in credit_notes.credit_notes(tx):
        if credit.invoice_id not in live:
            continue
        row = running.setdefault(credit.reason, [0, 0])
        row[0] += 1
        row[1] += credit.amount.cents
    found = [
        CreditReason(reason=reason, notes=counts[0], amount=Money(counts[1]))
        for reason, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.amount.cents, row.reason))


def billed(tx: Transaction) -> Money:
    """What the bills still standing charge, which the credits are a share of."""
    return sum_money(
        [
            balance.billed_gross(tx, invoice)
            for invoice in invoicing.list_invoices(tx)
            if invoice.voided_at is None
        ]
    )


def share(tx: Transaction) -> int:
    """The part of the billed money that has been credited back, in basis points."""
    charged = billed(tx)
    if charged.cents == 0:
        return 0
    credited = sum_money([row.amount for row in by_reason(tx)])
    return (
        Money(credited.cents)
        .scaled(numerator=BASIS_POINTS, denominator=charged.cents, rounding=Rounding.HALF_UP)
        .cents
    )
