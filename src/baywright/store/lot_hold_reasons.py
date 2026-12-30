"""
Why lots are on hold, added up by the reason written on them.

Each hold carries a sentence somebody typed at the moment they stopped the pallet. Read one
at a time they are anecdotes; added up they are the reason stock keeps stopping: a supplier
whose dates are short, a packaging fault, a count that never agreed.

The reasons are matched after trimming and lowering the text, because "Damaged pallet" and
"damaged pallet" are the same decision written twice. The original wording is kept in the
row so the page still reads like the warehouse talks.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import lots, stock

MAX_ROWS: Final[int] = 500
NO_REASON: Final[str] = "no reason recorded"


@dataclass(frozen=True, slots=True)
class HoldReason:
    """One reason: how many lots stand under it and how much stock that is."""

    reason: str
    lots: int
    quantity: Quantity


@dataclass(frozen=True, slots=True)
class HoldReasonReport:
    """Every reason stock is standing under, the most stock first."""

    reasons: list[HoldReason]

    @property
    def lots(self) -> int:
        """How many held lots hold stock."""
        return sum(reason.lots for reason in self.reasons)

    @property
    def quantity(self) -> Quantity:
        """How much stock is standing under a hold."""
        total = Quantity.zero()
        for reason in self.reasons:
            total = total + reason.quantity
        return total


def report(tx: Transaction, *, limit: int = MAX_ROWS) -> HoldReasonReport:
    """Add the held lots up by the reason written on them."""
    counted: dict[str, tuple[str, int, int]] = {}
    for lot in lots.list_lots(tx, limit=limit):
        if lot.status is not LotStatus.HOLD:
            continue
        quantity = sum(
            entry.quantity.milli for entry in stock.on_hand(tx, lot_id=lot.id, limit=limit)
        )
        if quantity <= 0:
            continue
        written = (lot.hold_reason or "").strip()
        key = written.lower() or NO_REASON
        label, count, total = counted.get(key, (written or NO_REASON, 0, 0))
        counted[key] = (label, count + 1, total + quantity)
    rows = [
        HoldReason(reason=label, lots=count, quantity=Quantity(total))
        for label, count, total in counted.values()
    ]
    rows.sort(key=lambda row: (-row.quantity.milli, row.reason))
    return HoldReasonReport(reasons=rows)
