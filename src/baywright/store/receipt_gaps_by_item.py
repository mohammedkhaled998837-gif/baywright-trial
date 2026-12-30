"""
Which items keep arriving with paperwork that disagrees with the ledger.

The supplier page answers who; this one answers what. An item whose lines are off on
delivery after delivery is either counted differently on the dock or confused with a similar
SKU, and both are worth knowing before the next order goes out.

The same gaps are read, added up per item, with the number of lines off and the size of the
difference.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.store import receipt_gaps

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ItemGaps:
    """One item: how many receipt lines are off and by how much."""

    sku: str
    lines: int
    gap: Quantity

    @property
    def short(self) -> bool:
        """Whether the deliveries moved less than their paperwork claimed."""
        return self.gap.milli < 0


@dataclass(frozen=True, slots=True)
class ItemGapReport:
    """Every item with a gap, the largest first."""

    checked: int
    items: list[ItemGaps]

    @property
    def gap(self) -> Quantity:
        """How much stock is unaccounted for across every item."""
        total = Quantity.zero()
        for item in self.items:
            total = total + item.gap
        return total


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> ItemGapReport:
    """Add the receipt gaps up per item."""
    found = receipt_gaps.report(tx, limit=limit)
    counted: dict[str, tuple[int, int]] = {}
    for gap in found.gaps:
        lines, total = counted.get(gap.sku, (0, 0))
        counted[gap.sku] = (lines + 1, total + gap.gap.milli)
    rows = [
        ItemGaps(sku=sku, lines=lines, gap=Quantity(total))
        for sku, (lines, total) in counted.items()
    ]
    rows.sort(key=lambda row: (-abs(row.gap.milli), row.sku))
    return ItemGapReport(checked=found.checked, items=rows)
