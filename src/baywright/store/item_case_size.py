"""
Setting or clearing how many units an item's case holds.

The case size is set once, when the item is created, and a supplier who changes the packing
leaves it wrong: picks are counted in the old case, a label says twelve when the box holds
ten, and the price the buyer agreed is per a case that no longer exists. Correcting the item
used to mean a new catalogue entry, which the receipts and orders already point away from.

The new size is validated as a whole number of at least two, and an empty one clears it,
which puts the item back on the list of items nobody gave a case size.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.spec.enums import UnitOfMeasure
from baywright.store import audit, items, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CaseSizeChange:
    """One change to an item's case size: the SKU, the old units and the new ones."""

    sku: str
    before: int | None
    after: int | None


def set_case_size(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    units: int | None,
) -> CaseSizeChange:
    """Record how many units a case holds, or clear it when nobody knows."""
    current = items.require(tx, item_id)
    if units is not None and units < 2:
        raise ConflictError("a case holds at least two units", units=units)
    if units is not None and current.uom is not UnitOfMeasure.CASE:
        raise ConflictError(
            "a case size only applies to an item counted in cases",
            uom=current.uom.value,
        )
    support.set_column(
        tx,
        table="item",
        identifier=current.id,
        column="units_per_case",
        value=units,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="item.case_size",
        entity="item",
        entity_id=current.id,
        detail={"sku": current.sku, "before": current.units_per_case, "after": units},
    )
    return CaseSizeChange(sku=current.sku, before=current.units_per_case, after=units)
