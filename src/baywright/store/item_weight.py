"""
Setting or clearing what an item weighs.

Weight is set when the item is created and, until now, never again. A supplier changes a
pack, a typo sends a gram figure into the kilogram field, a case size is corrected and the
weight that went with it is not: all of those leave a carrier pricing the wrong number, and
there was no way to fix it short of recreating the item, which the receipts and orders
already point at.

The new weight is validated as a positive whole number of grams, and an empty one clears it,
which puts the item back on the list of items nobody weighed rather than leaving a wrong
figure in place.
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
class WeightChange:
    """One change to an item's weight: the SKU, the old grams and the new ones."""

    sku: str
    before: int | None
    after: int | None


def set_weight(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    grams: int | None,
) -> WeightChange:
    """Record a new weight for an item in grams, or clear it when none is given."""
    current = items.require(tx, item_id)
    if grams is not None and grams <= 0:
        raise ConflictError("a weight is a positive number of grams", grams=grams)
    support.set_column(
        tx,
        table="item",
        identifier=current.id,
        column="weight_grams",
        value=grams,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="item.weight",
        entity="item",
        entity_id=current.id,
        detail={"sku": current.sku, "before": current.weight_grams, "after": grams},
    )
    return WeightChange(sku=current.sku, before=current.weight_grams, after=grams)
