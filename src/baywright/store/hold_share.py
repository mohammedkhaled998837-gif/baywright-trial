"""
How much of each supplier's stock is standing under a hold.

A hold is a decision to stop a pallet: damaged, wet, the wrong item, a date that does not
match the label. The reasons are written on each lot; this page asks the other question,
which supplier's deliveries keep needing one, because a supplier whose lots are stopped
again and again is a supplier whose next delivery will be stopped too.

The share is counted in lots, the same way the rejected share is, so the two pages can be
read side by side.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store import lots, partners

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierHolds:
    """One supplier: how many lots came in and how many are standing under a hold."""

    supplier: str
    lots: int
    held: int

    @property
    def share(self) -> int:
        """The held share as whole percent of the lots received."""
        return (self.held * 100) // self.lots


@dataclass(frozen=True, slots=True)
class HoldShare:
    """Every supplier whose stock is under a hold, the worst share first."""

    rows: list[SupplierHolds]

    @property
    def lots(self) -> int:
        """How many lots came in from the suppliers listed."""
        return sum(row.lots for row in self.rows)

    @property
    def held(self) -> int:
        """How many of them are held."""
        return sum(row.held for row in self.rows)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> HoldShare:
    """Add the held lots up by the supplier that sent them."""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    counted: dict[str, list[int]] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.supplier_id is None:
            continue
        supplier = codes.get(lot.supplier_id, lot.supplier_id)
        bucket = counted.setdefault(supplier, [0, 0])
        bucket[0] += 1
        if lot.status is LotStatus.HOLD:
            bucket[1] += 1
    rows = [
        SupplierHolds(supplier=supplier, lots=total, held=held)
        for supplier, (total, held) in counted.items()
        if held > 0
    ]
    rows.sort(key=lambda row: (-row.share, -row.held, row.supplier))
    return HoldShare(rows=rows)
