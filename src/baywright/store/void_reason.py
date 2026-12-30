"""Which reasons bills are voided for, and what money each reason took off the book.

A void rate says how often a bill was unsaid; it does not say why. A bill voided because the wrong
customer was picked is a moment of carelessness, one voided because the period was priced before the
work was finished is a process that ran too early, and one voided because the customer was billed
twice is a duplicate that will be billed again under another number. The reasons are on the bills
already, and grouping them is the difference between a rate nobody can act on and a list of things
to fix.

The share is of the bills issued, not of the money, because a reason is a mistake made per bill.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000
NO_REASON: Final[str] = "no reason given"


@dataclass(frozen=True, slots=True)
class VoidReason:
    """One reason: how many bills it voided and what they were worth."""

    reason: str
    bills: int
    voided: Money


def by_reason(tx: Transaction) -> list[tuple[VoidReason, int]]:
    """Each reason with its part of the bills issued, the one that voided most first."""
    running: dict[str, list[int]] = {}
    issued = 0
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        issued += 1
        if invoice.voided_at is None:
            continue
        reason = (invoice.void_reason or "").strip() or NO_REASON
        row = running.setdefault(reason, [0, 0])
        row[0] += 1
        row[1] += invoice.total.cents
    found = [
        VoidReason(reason=reason, bills=counts[0], voided=Money(counts[1]))
        for reason, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.bills, -row.voided.cents, row.reason))
    return [(row, _share_of(row.bills, issued)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A count's part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
