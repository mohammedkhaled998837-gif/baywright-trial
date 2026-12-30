"""
What part of the units handled each kind of document is.

A handling total says what the work cost; it does not say what the work was. A book whose units
are mostly receipts is a book of putaway, which needs floor space and a morning; a book whose
units are mostly shipments is a book of picking, which needs aisles and an afternoon. The
charges carry the kind of document and the units on it, so the split is arithmetic over rows
already billed.

The share is of the units, not of the money, because the money follows the rate card and the
question here is what the warehouse spent its hands on.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.scaled import Rounding
from baywright.store import handling

MAX_ROWS: Final[int] = 500
BASIS_POINTS: Final[int] = 10_000
MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class DocShare:
    """One kind of document: the units it moved and the part of the work that is."""

    kind: str
    documents: int
    units: int


def by_kind(tx: Transaction) -> list[tuple[DocShare, int]]:
    """Each kind of document with its part of the units handled, the one that moved most first."""
    running: dict[str, list[int]] = {}
    for charge in handling.charges(tx, limit=MAX_ROWS):
        row = running.setdefault(charge.document_kind.value, [0, 0])
        row[0] += 1
        row[1] += charge.quantity_milli
    whole = sum(counts[1] for counts in running.values())
    found = [
        DocShare(kind=kind, documents=counts[0], units=counts[1] // MILLI)
        for kind, counts in running.items()
    ]
    ranked = sorted(found, key=lambda row: (-row.units, row.kind))
    return [(row, _share_of(row.units * MILLI, whole)) for row in ranked]


def _share_of(part: int, whole: int) -> int:
    """A part of a whole in basis points, rounded the way money is rounded here."""
    if whole == 0:
        return 0
    return (
        Money(part)
        .scaled(numerator=BASIS_POINTS, denominator=whole, rounding=Rounding.HALF_UP)
        .cents
    )
