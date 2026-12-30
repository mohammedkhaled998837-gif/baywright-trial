"""
Suppliers we have taken deliveries from and cannot ring.

A supplier with no number is a supplier the gate cannot call, and it becomes a problem on
the day a delivery is short. The count that matters is not how many partners lack a number
but how many of them we actually deal with: a dormant record with no number is untidy, and a
supplier who delivered last week with no number is a hole in the wall.

So this reads the receipts, not the partner list. A supplier appears when a posted receipt
of theirs exists and their record carries no number, with the number of deliveries and the
day of the last one, so the number worth chasing first is the one at the top.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.store import partners, receiving, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierGap:
    """One supplier with deliveries recorded and no number to ring them on."""

    code: str
    name: str
    deliveries: int
    last_on: date


@dataclass(frozen=True, slots=True)
class GapList:
    """The suppliers to chase a number from, the busiest first."""

    checked: int
    gaps: list[SupplierGap]

    @property
    def deliveries(self) -> int:
        """How many deliveries came from suppliers nobody can ring."""
        return sum(gap.deliveries for gap in self.gaps)


def gaps(tx: Transaction, *, limit: int = MAX_ROWS) -> GapList:
    """Read the suppliers with posted receipts and no number recorded."""
    offset = warehouse.offset_hours(tx)
    suppliers = {partner.id: partner for partner in partners.list_partners(tx, limit=MAX_ROWS)}
    counted: dict[str, tuple[str, int, date]] = {}
    checked = 0
    for receipt in receiving.list_receipts(tx, limit=limit):
        posted_on = receipt.posted_at
        if posted_on is None:
            continue
        checked += 1
        supplier = suppliers.get(receipt.supplier_id)
        if supplier is None or supplier.phone:
            continue
        posted_day = day_of(posted_on, offset_hours=offset)
        name, deliveries, last_on = counted.get(supplier.code, (supplier.name, 0, posted_day))
        counted[supplier.code] = (name, deliveries + 1, max(last_on, posted_day))
    found = [
        SupplierGap(code=code, name=name, deliveries=deliveries, last_on=last_on)
        for code, (name, deliveries, last_on) in counted.items()
    ]
    found.sort(key=lambda gap: (-gap.deliveries, gap.code))
    return GapList(checked=checked, gaps=found)
