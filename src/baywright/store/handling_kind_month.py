"""How the handling money and the units moved split by month and by kind.

A handling total is one number for a month of work and it hides which part of the work grew. A month
whose shipments doubled while its receipts halved can carry the same money and be a very different
month to staff: shipments leave the building and have to be picked, receipts arrive and have to be
put away. The charges already carry the kind of document and the period they priced, so the split is
arithmetic over the rows that were billed, and no new record is needed.

The month is the month the priced period ended in, which is the month the work happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import handling

MAX_ROWS: Final[int] = 500
MILLI: Final[int] = 1000


@dataclass(frozen=True, slots=True)
class KindMonth:
    """One kind of document in one month: what it moved and what it earned."""

    month: str
    kind: str
    documents: int
    quantity_milli: int
    amount: Money

    @property
    def units(self) -> int:
        """The whole units on the documents, which is what a person counts."""
        return self.quantity_milli // MILLI


def by_month(tx: Transaction) -> list[KindMonth]:
    """Every month and kind with a charge in it, oldest month first, the biggest kind first."""
    running: dict[tuple[str, str], list[int]] = {}
    for charge in handling.charges(tx, limit=MAX_ROWS):
        month = f"{charge.period_end.year:04d}-{charge.period_end.month:02d}"
        row = running.setdefault((month, charge.document_kind.value), [0, 0, 0])
        row[0] += 1
        row[1] += charge.quantity_milli
        row[2] += charge.amount.cents
    found = [
        KindMonth(
            month=month,
            kind=kind,
            documents=counts[0],
            quantity_milli=counts[1],
            amount=Money(counts[2]),
        )
        for (month, kind), counts in running.items()
    ]
    return sorted(found, key=lambda row: (row.month, -row.amount.cents, row.kind))


def months(tx: Transaction) -> list[str]:
    """The months that carry any handling charge, oldest first, with no repeats."""
    seen: list[str] = []
    for row in by_month(tx):
        if row.month not in seen:
            seen.append(row.month)
    return seen
