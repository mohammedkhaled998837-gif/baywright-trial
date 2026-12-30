"""
Setting or clearing how long an item keeps.

Shelf life is set when the item is created, and a supplier who changes a recipe or a pack
changes how long the product keeps. The book kept the old number: every lot of that item was
dated against a life the supplier no longer claims, so stock was either thrown away early or
shipped too late, and there was no way to correct it short of a new catalogue entry.

The new life is validated as a whole number of days, and an empty one clears it, which puts
the item back on the list of items nothing holds to a date.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.store import audit, items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ShelfLifeChange:
    """One change to an item's shelf life: the SKU, the old days and the new ones."""

    sku: str
    before: int | None
    after: int | None


def set_shelf_life(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    days: int | None,
) -> ShelfLifeChange:
    """Record how many days an item keeps, or clear it when nobody dates it."""
    current = items.require(tx, item_id)
    if days is not None and days < 1:
        raise ConflictError("a shelf life is at least one day", days=days)
    support.set_column(
        tx,
        table="item",
        identifier=current.id,
        column="shelf_life_days",
        value=days,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="item.shelf_life",
        entity="item",
        entity_id=current.id,
        detail={"sku": current.sku, "before": current.shelf_life_days, "after": days},
    )
    return ShelfLifeChange(sku=current.sku, before=current.shelf_life_days, after=days)
