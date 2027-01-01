"""Positive stock grouped by lot status or by the kind of place it occupies."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import LocationKind, LotStatus
from baywright.store import items, locations, lots, stock


@dataclass(frozen=True, slots=True)
class LotStock:
    code: str
    sku: str
    quantity: Quantity


def by_status(tx: Transaction, status: LotStatus) -> list[LotStock]:
    selected = {lot.id: lot for lot in lots.list_lots(tx, status=status)}
    if not selected:
        return []
    skus = items.skus_by_id(tx)
    totals: dict[str, int] = defaultdict(int)
    for row in stock.on_hand(tx):
        if row.lot_id is not None and row.lot_id in selected:
            totals[row.lot_id] += row.quantity.milli
    found = [
        LotStock(
            code=selected[lot_id].code,
            sku=skus.get(selected[lot_id].item_id, selected[lot_id].item_id),
            quantity=Quantity(milli),
        )
        for lot_id, milli in totals.items()
        if milli > 0
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.code))


@dataclass(frozen=True, slots=True)
class ItemStock:
    sku: str
    quantity: Quantity
    places: int


def by_location_kind(tx: Transaction, kind: LocationKind) -> list[ItemStock]:
    selected = {place.id for place in locations.list_locations(tx, kind=kind)}
    if not selected:
        return []
    skus = items.skus_by_id(tx)
    totals: dict[str, int] = defaultdict(int)
    places: dict[str, set[str]] = defaultdict(set)
    for row in stock.on_hand(tx):
        if row.location_id is not None and row.location_id in selected:
            totals[row.item_id] += row.quantity.milli
            places[row.item_id].add(row.location_id)
    found = [
        ItemStock(skus.get(item_id, item_id), Quantity(milli), len(places[item_id]))
        for item_id, milli in totals.items()
        if milli > 0
    ]
    return sorted(found, key=lambda row: (-row.quantity.milli, row.sku))
