"""Wave planning: one walk that answers several orders at once.

A picker who walks the aisle once for three orders saves the walk, not the work.
Planning a wave therefore does what allocation does per order - propose the picks
each order needs - and then merges them into one route: the same location, item
and lot collected into one stop that names every order it serves, ordered by
coordinate so the walk goes forwards down the aisle.

The plan writes nothing. It is a proposal a picker reads, exactly like an
allocation, so a wave that nobody runs leaves no reservation behind.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import OrderStatus
from baywright.store import allocation, orders


@dataclass(frozen=True, slots=True)
class Stop:
    """One place to stop: how much of what, for which orders."""

    coordinate: str
    location_id: str
    item_id: str
    lot_id: str | None
    quantity: Quantity
    order_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Wave:
    """Every stop of one walk, and what the walk cannot cover."""

    order_ids: tuple[str, ...]
    stops: list[Stop] = field(default_factory=list)
    shortage: Quantity = Quantity(0)

    @property
    def is_covered(self) -> bool:
        """Whether the walk covers every line of every order in it."""
        return self.shortage.is_zero()


def _coordinates(tx: Transaction) -> dict[str, str]:
    """Each location's coordinate, so a wave can be ordered by the walk."""
    rows = tx.query_all("SELECT id, aisle, bay, level FROM location")
    return {
        str(row["id"]): f"{int(row['aisle']):02d}-{int(row['bay']):02d}-{int(row['level']):02d}"
        for row in rows
    }


def plan_wave(
    tx: Transaction,
    *,
    order_ids: list[str],
    strategy: allocation.Strategy = allocation.Strategy.FEFO,
    now: datetime | None = None,
) -> Wave:
    """Plan one walk over these orders, merged by place and ordered by coordinate."""
    coordinates = _coordinates(tx)
    stops: dict[tuple[str, str, str | None], tuple[int, list[str]]] = {}
    shortage = 0
    planned: list[str] = []
    # One shelf serves the whole wave: an order's plan may only offer what the
    # orders before it did not already promise.
    claimed: dict[tuple[str, str, str | None], int] = {}
    for order_id in order_ids:
        order = orders.ensure_status(
            orders.require(tx, order_id), expected=OrderStatus.OPEN, purpose="a wave"
        )
        plan = allocation.plan_order(
            tx, order_id=order.id, strategy=strategy, now=now, claimed=claimed
        )
        shortage += plan.shortage.milli
        planned.append(order.id)
        for line in plan.lines:
            for pick in line.picks:
                key = (pick.location_id, pick.item_id, pick.lot_id)
                quantity, names = stops.get(key, (0, []))
                stops[key] = (quantity + pick.quantity.milli, [*names, order.number])
    ordered = [
        Stop(
            coordinate=coordinates.get(location_id, ""),
            location_id=location_id,
            item_id=item_id,
            lot_id=lot_id,
            quantity=Quantity(quantity),
            order_ids=tuple(names),
        )
        for (location_id, item_id, lot_id), (quantity, names) in stops.items()
    ]
    ordered.sort(key=lambda stop: (stop.coordinate, stop.item_id, stop.lot_id or ""))
    return Wave(order_ids=tuple(planned), stops=ordered, shortage=Quantity(shortage))
