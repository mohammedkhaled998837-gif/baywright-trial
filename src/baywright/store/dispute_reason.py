"""Which reasons customers dispute bills for, and what money each reason holds back.

A dispute total says how much money is being argued over; it does not say what is being argued
about. A bill disputed because the rate is wrong is a rate card that was not agreed, one disputed
because the period is wrong is a billing run that covered the wrong days, and one disputed because
the customer was never told is a delivery problem rather than a billing one. The reasons are on the
bills already, and grouping them turns a number nobody can act on into a list of things to fix.

The share is of the bills issued, because a dispute is an argument about one bill. A bill that is
both disputed and voided is left to the void page: the argument was settled by unsaying the bill,
and counting it twice would show a problem bigger than it was.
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
class DisputeReason:
    """One reason: how many bills it disputes and what money it holds back."""

    reason: str
    bills: int
    disputed: Money


def by_reason(tx: Transaction) -> list[tuple[DisputeReason, int]]:
    """Each reason with its part of the bills issued, the one that disputes most first."""
    running: dict[str, list[int]] = {}
    issued = 0
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None:
            continue
        issued += 1
        if invoice.disputed_at is None:
            continue
        reason = (invoice.dispute_reason or "").strip() or NO_REASON
        row = running.setdefault(reason, [0, 0])
        row[0] += 1
        row[1] += invoice.total.cents
    found = [
        DisputeReason(reason=reason, bills=counts[0], disputed=Money(counts[1]))
        for reason, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.bills, -row.disputed.cents, row.reason))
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
