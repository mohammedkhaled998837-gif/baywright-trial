"""
How many items and lots a location takes.

A location is configured once, when it is created: whether it may hold more than one item,
and how many lots of that item. The building changes and the rules do not - a shelf becomes
a pick face for one fast mover, a bulk bay starts sharing two, a quarantine corner is told
to keep lots apart - and there was no way to say so short of creating a new location and
moving the stock.

Both settings are recorded on the location and audited, so a change that empties a shelf of
its stock rules is a change somebody made on a day.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.clock import Clock, to_text
from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.ids import IdFactory
from baywright.store import audit, locations, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class MixingChange:
    """One change to what a location may hold: its code, the rule and what it became."""

    code: str
    rule: str
    after: str


def set_mixed_items(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    location_id: str,
    allowed: bool,
) -> MixingChange:
    """Record whether a location may hold more than one item."""
    place = locations.require(tx, location_id)
    support.set_column(
        tx,
        table="location",
        identifier=place.id,
        column="allow_mixed_items",
        value=1 if allowed else 0,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="location.mixed_items",
        entity="location",
        entity_id=place.id,
        detail={"code": place.code, "allowed": allowed},
    )
    return MixingChange(
        code=place.code, rule="mixed items", after="allowed" if allowed else "refused"
    )


def set_max_lots(
    tx: Transaction,
    *,
    ids: IdFactory,
    clock: Clock,
    actor: str,
    location_id: str,
    lots: int,
) -> MixingChange:
    """Record how many lots of one item a location may hold."""
    if lots < 1:
        raise ConflictError("a location holds at least one lot", lots=lots)
    place = locations.require(tx, location_id)
    support.set_column(
        tx,
        table="location",
        identifier=place.id,
        column="max_lots",
        value=lots,
        updated_at=to_text(clock.now()),
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="location.max_lots",
        entity="location",
        entity_id=place.id,
        detail={"code": place.code, "lots": lots},
    )
    return MixingChange(code=place.code, rule="max lots", after=str(lots))
