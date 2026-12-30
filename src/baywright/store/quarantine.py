"""The stock that is not for sale: what is held, why, for how long, and how much of it.

Allocation already skips a lot whose status is not available, so the ledger stays right on
its own. What it cannot say is what the pile is worth leaving alone: a held lot ties up a
pallet, a location and a customer's order, and after a fortnight somebody has to decide
whether to release it, reject it or throw it away. This reads that pile back with the reason
somebody wrote beside it.

Rejected lots are listed too, and separately. A rejection is a judgement that the stock
itself is wrong, and it does not expire on its own: those are the pallets to take off the
shelf, not the ones to look at again.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LotStatus
from baywright.store import items as item_store
from baywright.store import lots, stock, warehouse

MAX_LOTS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class QuarantinedLot:
    """One lot out of circulation, with the story that put it there."""

    lot: str
    item_sku: str
    status: str
    reason: str
    since: date | None
    days: int | None
    quantity: Quantity
    expires_at: datetime | None


@dataclass(frozen=True, slots=True)
class QuarantineReport:
    """Everything held or rejected, and the quantity behind each half."""

    as_of: date
    entries: list[QuarantinedLot]
    held: int
    rejected: int
    held_quantity: Quantity
    rejected_quantity: Quantity


def _quantity_of(tx: Transaction, *, lot_id: str) -> Quantity:
    """How much of this lot is on the shelf right now, wherever it sits."""
    total = sum(entry.quantity.milli for entry in stock.on_hand(tx, lot_id=lot_id))
    return Quantity(total)


def _one(tx: Transaction, *, lot: lots.Lot, as_of: date) -> QuarantinedLot:
    """One lot as the page reads it."""
    item = item_store.require(tx, lot.item_id)
    offset = warehouse.offset_hours(tx)
    since = None if lot.hold_at is None else day_of(lot.hold_at, offset_hours=offset)
    return QuarantinedLot(
        lot=lot.code,
        item_sku=item.sku,
        status=lot.status.value,
        reason=lot.hold_reason or "",
        since=since,
        days=None if since is None else max(0, (as_of - since).days),
        quantity=_quantity_of(tx, lot_id=lot.id),
        expires_at=lot.expires_at,
    )


def report(tx: Transaction, *, as_of: date) -> QuarantineReport:
    """Read the held and rejected lots, the ones held longest first."""
    found: list[QuarantinedLot] = []
    for status in (LotStatus.HOLD, LotStatus.REJECTED):
        found.extend(
            _one(tx, lot=lot, as_of=as_of)
            for lot in lots.list_lots(tx, status=status, limit=MAX_LOTS)
        )
    entries = sorted(
        found,
        key=lambda entry: (
            entry.status != LotStatus.HOLD.value,
            -(entry.days or 0),
            entry.lot,
        ),
    )
    held = [entry for entry in entries if entry.status == LotStatus.HOLD.value]
    rejected = [entry for entry in entries if entry.status == LotStatus.REJECTED.value]
    return QuarantineReport(
        as_of=as_of,
        entries=entries,
        held=len(held),
        rejected=len(rejected),
        held_quantity=Quantity(sum(entry.quantity.milli for entry in held)),
        rejected_quantity=Quantity(sum(entry.quantity.milli for entry in rejected)),
    )
