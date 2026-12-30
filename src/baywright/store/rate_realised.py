"""What the handling money actually came to per unit, kind by kind.

A rate card states cents per unit and a bill charges it, so the realised rate should be the card.
Where it is not, something else is going on: a mixture of old and new rates inside the period, a
minimum charge, a re-run that priced a document twice. The charge carries the rate it used and the
units it priced, so the money over the units is a check the card cannot make on itself.

The realised rate is money per thousand units, because a handling rate is small enough that cents
hide the difference: a card at ten cents and a book realising nine look the same in a column of
cents and different in a column of pounds.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import handling

MAX_ROWS: Final[int] = 500
MILLI: Final[int] = 1000
PER_RATE: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class RealisedRate:
    """One kind of document: what it moved, what it earned, and the rate that comes out."""

    kind: str
    documents: int
    quantity_milli: int
    amount: Money

    @property
    def per_thousand(self) -> Money:
        """What a thousand units of this kind of document earned."""
        if self.quantity_milli == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=PER_RATE * MILLI,
            denominator=self.quantity_milli,
            rounding=Rounding.HALF_UP,
        )


def by_kind(tx: Transaction) -> list[RealisedRate]:
    """Each kind of document with its realised rate, the one that earned most first."""
    running: dict[str, list[int]] = {}
    for charge in handling.charges(tx, limit=MAX_ROWS):
        row = running.setdefault(charge.document_kind.value, [0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_milli
        row[2] += charge.amount.cents
    found = [
        RealisedRate(
            kind=kind,
            documents=counts[0],
            quantity_milli=counts[1],
            amount=Money(counts[2]),
        )
        for kind, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.amount.cents, row.kind))
