"""What the charges added after a bill went out were for.

A fee added after issue is money the bill did not have, and the reason on it is the only place
the decision is explained. One at a time they are small; added up by reason they are a picture
of what the rate card does not cover - waiting time, a second delivery, a pallet handled by
hand - which is the list a rate review starts from. The reasons are kept exactly as they were
written, so two spellings are two rows: a page that guessed which words meant the same thing
would be inventing a taxonomy nobody agreed to.

The share is against what the live bills charged, because a fee on a voided bill is not money
anybody owes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import fees, invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class FeeReason:
    """One reason a fee was added for, with what it has earned."""

    reason: str
    fees: int
    amount: Money

    @property
    def average(self) -> Money:
        """What one fee under this reason comes to."""
        if self.fees == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=1, denominator=self.fees, rounding=Rounding.HALF_UP
        )


def _live_numbers(tx: Transaction) -> set[str]:
    """The numbers of the bills that still stand, which a fee can count against."""
    return {
        invoice.number
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None
    }


def by_reason(tx: Transaction) -> list[FeeReason]:
    """Every reason a fee was added for, the most valuable first."""
    live = _live_numbers(tx)
    running: dict[str, list[int]] = {}
    for fee in fees.fees(tx, limit=MAX_ROWS):
        if fee.invoice_number not in live:
            continue
        row = running.setdefault(fee.reason, [0, 0])
        row[0] += 1
        row[1] += fee.amount.cents
    found = [
        FeeReason(reason=reason, fees=counts[0], amount=Money(counts[1]))
        for reason, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.amount.cents, row.reason))


def billed(tx: Transaction) -> Money:
    """What the bills still standing charged, which the fees are a share of."""
    return sum_money(
        [
            invoice.subtotal
            for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
            if invoice.voided_at is None
        ]
    )


def share(tx: Transaction) -> int:
    """The part of the billed money that was added after issue, in basis points."""
    charged = billed(tx)
    if charged.cents == 0:
        return 0
    added = sum_money([row.amount for row in by_reason(tx)])
    return (
        Money(added.cents)
        .scaled(numerator=BASIS_POINTS, denominator=charged.cents, rounding=Rounding.HALF_UP)
        .cents
    )
