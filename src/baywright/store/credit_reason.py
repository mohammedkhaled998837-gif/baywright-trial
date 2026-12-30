"""Which reasons the money is credited back for, and how much each reason costs.

A credit total says what the warehouse has given back; it does not say what it was given back for.
A credit for a counting error is a warehouse problem, one for a late delivery is a transport
problem, and one written as goodwill is a decision somebody made on the customer's account. The
reasons are on the credit notes already, and grouping them is the difference between a cost nobody
can reduce and three costs with three different owners.

The share is of the money credited, not of the notes, because a reason that produces one large note
is a different cost from one that produces forty small ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import credit_notes

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000
NO_REASON: Final[str] = "no reason given"


@dataclass(frozen=True, slots=True)
class CreditReason:
    """One reason: how many credit notes it produced and what it gave back."""

    reason: str
    notes: int
    credited: Money


def by_reason(tx: Transaction) -> list[tuple[CreditReason, int]]:
    """Each reason with its part of the credited money, the one that cost most first."""
    running: dict[str, list[int]] = {}
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        reason = credit.reason.strip() or NO_REASON
        row = running.setdefault(reason, [0, 0])
        row[0] += 1
        row[1] += credit.amount.cents
    whole = sum(counts[1] for counts in running.values())
    found = [
        CreditReason(reason=reason, notes=counts[0], credited=Money(counts[1]))
        for reason, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.credited.cents, row.reason))
    return [(row, _share_of(row.credited.cents, whole)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
