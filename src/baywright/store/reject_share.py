"""
How much of each supplier's stock was rejected.

Rejecting a lot is the moment a delivery is refused after it arrived: the pallet was
accepted at the door, counted, and then found unfit. One rejection is a bad day; a share of
a supplier's lots is a supplier problem, and it is the only number that makes the difference
visible without reading every lot.

The share is counted in lots, not in quantity, because a rejected pallet is a decision
somebody made once, whatever it weighed. A supplier whose lots were all rejected reads as
100% and is the first name on the page.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store import lots, partners

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class SupplierRejects:
    """One supplier: how many lots came in and how many were rejected."""

    supplier: str
    lots: int
    rejected: int

    @property
    def share(self) -> int:
        """The rejected share as whole percent of the lots received."""
        return (self.rejected * 100) // self.lots


@dataclass(frozen=True, slots=True)
class RejectShare:
    """Every supplier whose stock was rejected, the worst share first."""

    rows: list[SupplierRejects]

    @property
    def lots(self) -> int:
        """How many lots came in from the suppliers listed."""
        return sum(row.lots for row in self.rows)

    @property
    def rejected(self) -> int:
        """How many of them were rejected."""
        return sum(row.rejected for row in self.rows)


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> RejectShare:
    """Add the rejected lots up by the supplier that sent them."""
    codes = {partner.id: partner.code for partner in partners.list_partners(tx, limit=limit)}
    counted: dict[str, list[int]] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.supplier_id is None:
            continue
        supplier = codes.get(lot.supplier_id, lot.supplier_id)
        bucket = counted.setdefault(supplier, [0, 0])
        bucket[0] += 1
        if lot.status is LotStatus.REJECTED:
            bucket[1] += 1
    rows = [
        SupplierRejects(supplier=supplier, lots=total, rejected=rejected)
        for supplier, (total, rejected) in counted.items()
        if rejected > 0
    ]
    rows.sort(key=lambda row: (-row.share, -row.rejected, row.supplier))
    return RejectShare(rows=rows)
