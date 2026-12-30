"""
Who to ring about stock that never reached a shelf.

The putaway worklist says what is waiting; it does not say who to ask about it. When a
pallet arrives short or never arrives at all, the answer is a call to the supplier, and the
number to make it on is on the partner record - or is not, which is its own answer and its
own problem.

Each receipt with lines still waiting is one row: the supplier, the number, how much is
outstanding and how long it has been waiting. A receipt whose supplier has no number is
counted apart instead of being dropped, because a chase list that silently leaves out the
suppliers nobody can ring is a list that lies.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import partners, putaway_worklist, receiving

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class Chase:
    """One receipt waiting on a shelf, and the supplier to ring about it."""

    number: str
    supplier: str
    phone: str | None
    outstanding: Quantity
    age_days: int

    @property
    def ringable(self) -> bool:
        """Whether there is a number to make the call on."""
        return bool(self.phone)


@dataclass(frozen=True, slots=True)
class ChaseList:
    """Every receipt with stock waiting, the longest wait first."""

    receipts: int
    chases: list[Chase]

    @property
    def ringable(self) -> int:
        """How many of the receipts can be chased on the telephone."""
        return sum(1 for chase in self.chases if chase.ringable)

    @property
    def outstanding(self) -> Quantity:
        """How much stock in total is waiting."""
        total = Quantity.zero()
        for chase in self.chases:
            total = total + chase.outstanding
        return total


def chase_list(tx: Transaction, *, as_of: date, limit: int = MAX_ROWS) -> ChaseList:
    """Build the chase list from the receipts whose lines are still waiting."""
    waiting = putaway_worklist.worklist(tx, as_of=as_of, limit=limit)
    numbers = {
        partner.code: partner.phone for partner in partners.list_partners(tx, limit=MAX_ROWS)
    }
    by_number: dict[str, Chase] = {}
    suppliers: dict[str, str] = {}
    for receipt in receiving.list_receipts(tx, limit=limit):
        suppliers[receipt.number] = receipt.supplier_id
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=MAX_ROWS)}
    for line in waiting.lines:
        supplier = codes.get(suppliers.get(line.number, ""), "")
        found = by_number.get(line.number)
        if found is None:
            by_number[line.number] = Chase(
                number=line.number,
                supplier=supplier,
                phone=numbers.get(supplier),
                outstanding=line.outstanding,
                age_days=line.age_days,
            )
            continue
        by_number[line.number] = Chase(
            number=found.number,
            supplier=found.supplier,
            phone=found.phone,
            outstanding=found.outstanding + line.outstanding,
            age_days=max(found.age_days, line.age_days),
        )
    chases = sorted(by_number.values(), key=lambda chase: (-chase.age_days, chase.number))
    return ChaseList(receipts=waiting.receipts, chases=chases)
