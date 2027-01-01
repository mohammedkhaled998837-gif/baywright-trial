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

from baywright.db.connection import Transaction
from baywright.spec.enums import LotStatus
from baywright.store import supplier_lots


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


def report(tx: Transaction, *, limit: int | None = None) -> HoldShare:
    """Add the held lots up by the supplier that sent them."""
    counts = supplier_lots.counts(tx, LotStatus.HOLD, limit=limit)
    return HoldShare(rows=[SupplierHolds(*row) for row in counts])
