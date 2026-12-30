"""How much work each kind of document was, and what it earned.

A handling bill says what the work cost the customer. It does not say how much work there
was, and the two answers are not the same question: a month of small receipts and a month
of a few large ones can bill the same money while costing the warehouse very different
hours. The charge already carries the units it was priced on, so the count of documents and
the quantity they moved are both on the record and nothing adds them up.

The average is per document rather than per unit, because a document is what the warehouse
actually has to handle: it is opened, checked in and put away once, whatever is on it. A
falling average with a rising document count is more work for less money, and that is the
shape worth seeing before the invoice goes out.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money, sum_money
from baywright.scaled import Rounding
from baywright.store import handling

MAX_CHARGES: Final[int] = 500
MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class DocumentVolume:
    """One kind of document, or one month of them: how many, how much, what each earned."""

    key: str
    documents: int
    quantity_milli: int
    amount: Money

    @property
    def quantity(self) -> str:
        """The units moved, in whole units with the milli part kept when there is one."""
        whole, remainder = divmod(self.quantity_milli, MILLI)
        return f"{whole}" if remainder == 0 else f"{whole}.{remainder:03d}".rstrip("0")

    @property
    def average(self) -> Money:
        """What one document earned, which is the number a document count has to be read with."""
        if self.documents == 0:
            return Money(0)
        return Money(self.amount.cents).scaled(
            numerator=1, denominator=self.documents, rounding=Rounding.HALF_UP
        )


def _gather(charges: list[handling.HandlingCharge], keys: list[str]) -> list[DocumentVolume]:
    """Add the charges up under their keys, keeping the order the keys came in."""
    running: dict[str, list[int]] = {}
    for charge, key in zip(charges, keys, strict=True):
        row = running.setdefault(key, [0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_milli
        row[2] += charge.amount.cents
    return [
        DocumentVolume(
            key=key,
            documents=counts[0],
            quantity_milli=counts[1],
            amount=Money(counts[2]),
        )
        for key, counts in running.items()
    ]


def by_kind(tx: Transaction) -> list[DocumentVolume]:
    """Every kind of document the warehouse has charged for, the busiest first."""
    charges = handling.charges(tx, limit=MAX_CHARGES)
    found = _gather(charges, [charge.document_kind.value for charge in charges])
    return sorted(found, key=lambda row: (-row.documents, row.key))


def by_month(tx: Transaction) -> list[DocumentVolume]:
    """The same documents by the month their period started in, oldest month first."""
    charges = handling.charges(tx, limit=MAX_CHARGES)
    months = [
        f"{charge.period_start.year:04d}-{charge.period_start.month:02d}" for charge in charges
    ]
    found = _gather(charges, months)
    return sorted(found, key=lambda row: row.key)


def total(tx: Transaction) -> Money:
    """What all the handling charges came to, which the averages have to divide."""
    return sum_money([charge.amount for charge in handling.charges(tx, limit=MAX_CHARGES)])
