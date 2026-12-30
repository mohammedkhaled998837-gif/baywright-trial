"""Stock that left without a customer: adjustments and count corrections, by item.

Every other way out of the warehouse has a document behind it - a shipment has an order, a
return has a customer, a transfer has a destination. Two kinds do not: the adjustment somebody
wrote off, and the correction a count posted when the shelf disagreed with the ledger. Those
are the two places stock disappears, and they are the only two where the quantity alone does
not explain itself.

So this adds them up per item over a window, worst first, with the note somebody left beside
each one. The figure is the money nobody can bill, which is why it belongs on a page somebody
reads rather than in a ledger nobody opens.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind

LOST_KINDS: Final[tuple[str, ...]] = (
    MoveKind.ADJUSTMENT.value,
    MoveKind.COUNT_CORRECTION.value,
)


@dataclass(frozen=True, slots=True)
class ShrinkageRow:
    """One item's losses in a window, with the notes somebody left beside them."""

    sku: str
    name: str
    losses: int
    gains: int
    notes: list[str]

    @property
    def net(self) -> Quantity:
        """What the item lost overall: the losses less anything a correction put back."""
        return Quantity(self.losses - self.gains)


def _window(period_start: date, period_end: date) -> tuple[datetime, datetime]:
    """The half-open instant range a period of days covers, in UTC."""
    return (
        datetime.combine(period_start, time.min, tzinfo=timezone.utc),
        datetime.combine(period_end, time.min, tzinfo=timezone.utc),
    )


def report(tx: Transaction, *, period_start: date, period_end: date) -> list[ShrinkageRow]:
    """Every item that lost stock without a customer, the biggest loss first."""
    start, end = _window(period_start, period_end)
    rows = tx.query_all(
        "SELECT item.sku AS sku, item.name AS name, move.quantity_milli AS quantity, "
        "move.note AS note FROM stock_move move JOIN item ON item.id = move.item_id "
        "WHERE move.kind IN (?, ?) AND move.occurred_at >= ? AND move.occurred_at < ? "
        "ORDER BY move.occurred_at",
        (*LOST_KINDS, start.isoformat(), end.isoformat()),
    )
    found: dict[str, dict[str, object]] = {}
    for row in rows:
        sku = str(row["sku"])
        bucket = found.setdefault(
            sku, {"name": str(row["name"]), "losses": 0, "gains": 0, "notes": []}
        )
        quantity = int(row["quantity"])
        if quantity < 0:
            bucket["losses"] = int(bucket["losses"]) - quantity  # type: ignore[call-overload]
        else:
            bucket["gains"] = int(bucket["gains"]) + quantity  # type: ignore[call-overload]
        note = row["note"]
        if note is not None and str(note).strip():
            notes = bucket["notes"]
            if isinstance(notes, list):
                notes.append(str(note).strip())
    return sorted(
        [
            ShrinkageRow(
                sku=sku,
                name=str(bucket["name"]),
                losses=int(bucket["losses"]),  # type: ignore[call-overload]
                gains=int(bucket["gains"]),  # type: ignore[call-overload]
                notes=list(bucket["notes"]),  # type: ignore[call-overload]
            )
            for sku, bucket in found.items()
        ],
        key=lambda entry: (-entry.net.milli, entry.sku),
    )
