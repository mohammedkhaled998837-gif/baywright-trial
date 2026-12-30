"""
How much of the building came from each supplier.

One supplier sending most of the stock is not a fault in the ledger; it is a risk in the
business. If that supplier stops, the shelves empty and there is nothing on the floor to
switch to, and nothing in a stock report says so because every row looks healthy on its own.

The share is counted in lots, the unit a delivery actually is, so a supplier sending one
huge pallet a month does not read the same as one sending a pallet a week.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import lots, partners

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierShare:
    """One supplier: how many lots arrived and what part of all the lots that is."""

    supplier: str
    lots: int
    share: int


@dataclass(frozen=True, slots=True)
class SupplierMix:
    """Every supplier that sent stock, the largest share first."""

    rows: list[SupplierShare]

    @property
    def lots(self) -> int:
        """How many lots arrived in total."""
        return sum(row.lots for row in self.rows)

    @property
    def top(self) -> int:
        """The largest single share, in whole percent."""
        return 0 if not self.rows else self.rows[0].share


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> SupplierMix:
    """Add the lots up by the supplier that sent them."""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    counted: dict[str, int] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.supplier_id is None:
            continue
        supplier = codes.get(lot.supplier_id, lot.supplier_id)
        counted[supplier] = counted.get(supplier, 0) + 1
    total = sum(counted.values())
    rows = [
        SupplierShare(supplier=supplier, lots=count, share=(count * 100) // total)
        for supplier, count in counted.items()
    ]
    rows.sort(key=lambda row: (-row.lots, row.supplier))
    return SupplierMix(rows=rows)
