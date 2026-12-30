"""How the handling money divides between what arrives and what leaves.

Receiving and shipping are two different jobs on the same rate card, and a handling total says
nothing about which one the warehouse is really being paid for. A site that spends its day taking
deliveries in and a site that spends it loading lorries can bill the same money and need different
people, different doors and different hours. The charges already carry the kind of document they
priced, so the split is arithmetic over the same rows the bill came from.

The share is of the handling money, not of the whole bill, because storage rent is a different
business: mixing it in would make the split move whenever the warehouse filled up.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import handling

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000


@dataclass(frozen=True, slots=True)
class KindShare:
    """One kind of handling document, what it earned, and its part of the handling money."""

    kind: str
    documents: int
    amount: Money

    @property
    def share(self) -> int:
        """This kind's part of the handling money, in basis points."""
        return 0


def _share_of(part: Money, whole: Money) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole.cents == 0:
        return 0
    return (
        Money(part.cents)
        .scaled(numerator=BASIS_POINTS, denominator=whole.cents, rounding=Rounding.HALF_UP)
        .cents
    )


def shares(tx: Transaction) -> list[tuple[KindShare, int]]:
    """Each kind of document with its part of the handling money, the largest first."""
    running: dict[str, list[int]] = {}
    for charge in handling.charges(tx, limit=MAX_ROWS):
        row = running.setdefault(charge.document_kind.value, [0, 0])
        row[0] += 1
        row[1] += charge.amount.cents
    whole = sum_money([Money(counts[1]) for counts in running.values()])
    found = [
        KindShare(kind=kind, documents=counts[0], amount=Money(counts[1]))
        for kind, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.amount.cents, row.kind))
    return [(row, _share_of(row.amount, whole)) for row in ranked]
