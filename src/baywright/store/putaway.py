"""Putaway: choosing where received stock goes, and moving it there.

A candidate location has to clear four tests before it can hold a quantity: it
must be a storage kind that is active, its environment must satisfy the item,
its remaining capacity must cover the quantity, and its mixing rules must allow
this item and this lot. Capacity is what the ledger says is already there, not a
column a second writer could disagree with.

The order matters as much as the rules. A location that already holds the same
item and lot comes first, because that is one fewer partial place to count, then
a location holding the same item, then an empty one. Ties fall back to the
coordinate, so the same delivery lands in the same place every time.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.clock import Clock
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, RecordStatus
from baywright.store import items as item_store
from baywright.store import locations, stock
from baywright.store import locations as location_store
from baywright.store import lots as lot_store

REFERENCE: str = "putaway"


@dataclass(frozen=True, slots=True)
class Candidate:
    """A location that can take a quantity, and why it ranked where it did."""

    location: location_store.Location
    remaining: Quantity
    holds_item: bool
    holds_lot: bool

    @property
    def rank(self) -> tuple[int, str]:
        """Sort key: the same lot first, then the same item, then the coordinate."""
        return (0 if self.holds_lot else 1 if self.holds_item else 2, self.location.coordinate)


def _unplaced_of(
    tx: Transaction, *, item_id: str, lot_id: str | None, owner_id: str | None
) -> Quantity:
    """Unplaced stock of exactly this lot, or of no lot at all.

    A lot is part of what a quantity is, not a label on it: counting every lot of
    the item together and then writing the move without a lot would invent stock
    that no delivery ever brought in.
    """
    rows = stock.on_hand(tx, item_id=item_id, unplaced_only=True)
    return Quantity(
        sum(
            entry.quantity.milli
            for entry in rows
            if entry.lot_id == lot_id and entry.owner_id == owner_id
        )
    )


def _held_at(rows: list[stock.OnHand]) -> set[tuple[str, str | None]]:
    """Which (item, lot) pairs the ledger holds in one location.

    The whole location is described, not just the item being placed: a mixing rule
    is a rule about what else is already there, so hiding the other items would
    make every location look empty.
    """
    return {(entry.item_id, entry.lot_id) for entry in rows if entry.quantity.is_positive()}


def _refusal(
    place: location_store.Location,
    *,
    rows: list[stock.OnHand],
    item: item_store.Item,
    lot_id: str | None,
    quantity: Quantity,
) -> str:
    """Why this place cannot take the quantity, or nothing when it can."""
    if place.status is not RecordStatus.ACTIVE:
        return "it is not in use"
    if not place.kind.stores_stock:
        return "it is not a storage place"
    if not place.accepts(item.storage_requirement):
        return f"{item.sku} needs {item.storage_requirement.value} storage"
    room = Quantity(place.capacity.milli - sum(entry.quantity.milli for entry in rows))
    if room.milli < quantity.milli:
        return f"it has room for {room.format()}"
    if not _fits(place, here=_held_at(rows), item_id=item.id, lot_id=lot_id):
        return "it does not take another item or lot beside what it holds"
    return ""


def _fits(
    place: location_store.Location,
    *,
    here: set[tuple[str, str | None]],
    item_id: str,
    lot_id: str | None,
) -> bool:
    """Whether the location's mixing rules allow this item and lot."""
    others = {key for key in here if key != (item_id, lot_id)}
    if not others:
        return True
    if not place.allow_mixed_items and any(other[0] != item_id for other in others):
        return False
    if (item_id, lot_id) in here:
        return True
    return place.allow_mixed_lots and len({key[1] for key in here} | {lot_id}) <= place.max_lots


def candidates(
    tx: Transaction,
    *,
    item_id: str,
    quantity: Quantity,
    lot_id: str | None = None,
    limit: int | None = None,
) -> list[Candidate]:
    """The locations that can take this quantity of this item, best first."""
    item = item_store.require(tx, item_id)
    placed = stock.by_location(tx)
    found: list[Candidate] = []
    for place in location_store.list_locations(tx, status=RecordStatus.ACTIVE, limit=limit):
        rows = placed.get(place.id, [])
        if _refusal(place, rows=rows, item=item, lot_id=lot_id, quantity=quantity):
            continue
        used = Quantity(sum(entry.quantity.milli for entry in rows))
        remaining = Quantity(place.capacity.milli - used.milli)
        lots_here = _held_at(rows)
        found.append(
            Candidate(
                location=place,
                remaining=remaining,
                holds_item=any(key[0] == item_id for key in lots_here),
                holds_lot=(item_id, lot_id) in lots_here,
            )
        )
    found.sort(key=lambda candidate: candidate.rank)
    return found


def _check_it_can_be_placed(
    tx: Transaction,
    *,
    item_id: str,
    quantity: Quantity,
    lot_id: str | None,
    owner_id: str | None,
) -> None:
    """Refuse a quantity the dock does not hold, before a location is chosen."""
    if quantity.milli <= 0:
        raise ConflictError("putaway moves a positive quantity", quantity=quantity.format())
    if lot_id is not None:
        lot_store.require(tx, lot_id)
    unplaced = _unplaced_of(tx, item_id=item_id, lot_id=lot_id, owner_id=owner_id)
    if unplaced.milli < quantity.milli:
        raise ConflictError(
            "not enough unplaced stock for this putaway",
            item_id=item_id,
            requested=quantity.format(),
            unplaced=unplaced.format(),
            hint="name the lot this stock belongs to with --lot",
        )


def target_for(
    tx: Transaction,
    *,
    item_id: str,
    quantity: Quantity,
    lot_id: str | None,
    location_id: str | None,
) -> locations.Location:
    """The place this quantity goes to: the best fit, or the named one if it fits.

    A named location is checked against the same rules as an offered one, so a full
    or incompatible place is refused rather than quietly accepted.
    """
    if location_id is None:
        ranked = candidates(tx, item_id=item_id, quantity=quantity, lot_id=lot_id)
        if not ranked:
            raise ConflictError(
                "no location can take this quantity", item_id=item_id, quantity=quantity.format()
            )
        return ranked[0].location
    target = location_store.require(tx, location_id)
    reason = _refusal(
        target,
        rows=stock.by_location(tx).get(target.id, []),
        item=item_store.require(tx, item_id),
        lot_id=lot_id,
        quantity=quantity,
    )
    if reason:
        raise ConflictError(
            f"{target.code} cannot take this quantity: {reason}",
            location_id=target.id,
            quantity=quantity.format(),
        )
    return target


def _move(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    quantity: Quantity,
    lot_id: str | None,
    location_id: str,
    note: str | None,
    owner_id: str | None,
) -> stock.StockMove:
    """One leg of the putaway: negative leaves the dock, positive arrives."""
    return stock.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        request=stock.MoveRequest(
            kind=MoveKind.PUTAWAY,
            item_id=item_id,
            quantity=quantity,
            reference_type=REFERENCE,
            reference_id=location_id,
            lot_id=lot_id,
            location_id=None if quantity.milli < 0 else location_id,
            owner_id=owner_id,
            note=note,
        ),
    )


def place(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    item_id: str,
    quantity: Quantity,
    lot_id: str | None = None,
    location_id: str | None = None,
    note: str | None = None,
    owner_id: str | None = None,
) -> stock.StockMove:
    """Move a quantity of unplaced stock into a location.

    Without a named location the best candidate is chosen. With one, the same
    rules are checked against it, so naming a full or incompatible place is
    refused rather than quietly accepted.
    """
    owner_id = stock.source_owner(
        tx, item_id=item_id, lot_id=lot_id, location_id=None, owner_id=owner_id
    )
    _check_it_can_be_placed(
        tx, item_id=item_id, quantity=quantity, lot_id=lot_id, owner_id=owner_id
    )
    target = target_for(
        tx, item_id=item_id, quantity=quantity, lot_id=lot_id, location_id=location_id
    )
    # A putaway is a transfer, not a second receipt: the stock leaves the dock and
    # arrives on the shelf under one reference, so the total never doubles.
    _move(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        item_id=item_id,
        quantity=Quantity(-quantity.milli),
        lot_id=lot_id,
        location_id=target.id,
        owner_id=owner_id,
        note=note,
    )
    return _move(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        item_id=item_id,
        quantity=quantity,
        lot_id=lot_id,
        location_id=target.id,
        owner_id=owner_id,
        note=note,
    )


def unplaced(tx: Transaction, *, limit: int | None = None) -> list[stock.OnHand]:
    """Stock that has been posted but is not in a location yet."""
    return stock.on_hand(tx, unplaced_only=True, limit=limit)
