"""Allocation: which stock answers an order line, and in what order.

Planning reads availability without writing stock. The allocate command reserves
a covered plan in its write transaction. Picking consumes the reservation when
stock moves to staging, and cancellation releases it without a movement.

Two strategies decide the order stock is taken in. First-expired, first-out takes
the lot that goes off soonest, which is what a warehouse handling food or medicine
needs. First-in, first-out takes the lot that arrived first, which is what a
warehouse of stable goods needs. Both then break ties by received date, so the
same order always proposes the same picks.

Only stock that is placed in a location, whose lot is available, whose location is
one a picker can walk to, and whose lot has not gone off can be picked. Stock on
the dock is not stock a picker can reach, stock in quarantine or staging belongs
to somebody else's decision, and an expired lot is waste, not a shipment.

An order is planned as a whole. The first line claims the stock it takes, and the
next line for the same item sees what is left, so two lines can never promise the
same carton and hand the picker a shelf balance that goes negative.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum

from baywright.clock import Clock, SystemClock, expiry_day
from baywright.db.connection import Transaction
from baywright.ids import IdFactory
from baywright.quantity import Quantity
from baywright.spec.enums import LocationKind, LotStatus, OrderStatus
from baywright.store import audit, orders, stock, support, warehouse

LATEST: datetime = datetime.max.replace(tzinfo=timezone.utc)


StockKey = tuple[str, str, str, str | None]


class Strategy(str, Enum):
    """How allocation decides which lot to take first."""

    FEFO = "fefo"
    FIFO = "fifo"


@dataclass(frozen=True, slots=True)
class Pick:
    """One proposed pick: this much of this lot, from this location."""

    line_no: int
    item_id: str
    location_id: str
    quantity: Quantity
    lot_id: str | None = None
    expires_at: datetime | None = None
    received_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class LinePlan:
    """What allocation can do about one ordered line."""

    line_no: int
    item_id: str
    ordered: Quantity
    picks: list[Pick] = field(default_factory=list)

    @property
    def allocated(self) -> Quantity:
        """How much of the line the picks cover."""
        return Quantity(sum(pick.quantity.milli for pick in self.picks))

    @property
    def shortage(self) -> Quantity:
        """How much of the line no placed, available stock can cover."""
        return Quantity(max(0, self.ordered.milli - self.allocated.milli))

    @property
    def is_covered(self) -> bool:
        """Whether the picks cover the whole line."""
        return self.shortage.is_zero()


@dataclass(frozen=True, slots=True)
class Plan:
    """Everything allocation proposes for one order."""

    order_id: str
    strategy: Strategy
    lines: list[LinePlan] = field(default_factory=list)

    @property
    def is_covered(self) -> bool:
        """Whether every line is covered by placed, available stock."""
        return all(line.is_covered for line in self.lines)

    @property
    def free(self) -> Quantity:
        """Quantity available towards this request, after other orders' holds."""
        return Quantity(sum(line.allocated.milli for line in self.lines))

    @property
    def shortage(self) -> Quantity:
        """The total the order is short by."""
        return Quantity(sum(line.shortage.milli for line in self.lines))


def _sort_key(entry: stock.OnHand, strategy: Strategy) -> tuple[bool, datetime, datetime]:
    """Rank one on-hand row: the lot's expiry (FEFO) or arrival (FIFO) first."""
    expires = entry.expires_at or LATEST
    received = entry.received_at or LATEST
    if strategy is Strategy.FEFO:
        return (entry.expires_at is None, expires, received)
    return (False, received, expires)


def _kinds(tx: Transaction) -> dict[str, LocationKind]:
    """Every location's kind, so availability does not need a lookup per row."""
    return {
        str(row["id"]): LocationKind(str(row["kind"]))
        for row in tx.query_all("SELECT id, kind FROM location")
    }


PICKABLE: frozenset[LocationKind] = frozenset({LocationKind.PICK, LocationKind.BULK})


def _available(
    entry: stock.OnHand, *, kinds: dict[str, LocationKind], today: date, offset: int
) -> bool:
    """Whether this on-hand row is stock a picker can actually reach."""
    if not entry.is_placed or not entry.quantity.is_positive():
        return False
    if entry.lot_status not in {None, LotStatus.AVAILABLE}:
        return False
    if kinds.get(str(entry.location_id)) not in PICKABLE:
        return False
    return entry.expires_at is None or expiry_day(entry.expires_at, offset_hours=offset) >= today


def plan_line(
    tx: Transaction,
    *,
    line: orders.OrderLine,
    owner_id: str,
    strategy: Strategy = Strategy.FEFO,
    claimed: dict[StockKey, int],
    kinds: dict[str, LocationKind] | None = None,
    now: datetime | None = None,
) -> LinePlan:
    """Propose picks for one ordered line, best lot first.

    ``claimed`` carries what earlier lines of the same order already promised, so
    this line only offers stock nobody else has taken yet.
    """
    kinds = _kinds(tx) if kinds is None else kinds
    now = SystemClock().now() if now is None else now
    offset = warehouse.offset_hours(tx)
    today = warehouse.calendar_day(tx, now)
    plan = LinePlan(line_no=line.line_no, item_id=line.item_id, ordered=line.quantity)
    rows = [
        entry
        for entry in stock.on_hand(tx, item_id=line.item_id, owner_id=owner_id)
        if _available(entry, kinds=kinds, today=today, offset=offset)
    ]
    rows.sort(key=lambda entry: _sort_key(entry, strategy))
    remaining = line.quantity.milli
    for entry in rows:
        if remaining <= 0:
            break
        key = (owner_id, str(entry.location_id), entry.item_id, entry.lot_id)
        free = entry.quantity.milli - claimed.get(key, 0)
        if free <= 0:
            continue
        taken = min(remaining, free)
        claimed[key] = claimed.get(key, 0) + taken
        plan.picks.append(
            Pick(
                line_no=line.line_no,
                item_id=line.item_id,
                location_id=str(entry.location_id),
                quantity=Quantity(taken),
                lot_id=entry.lot_id,
                expires_at=entry.expires_at,
                received_at=entry.received_at,
            )
        )
        remaining -= taken
    return plan


@dataclass(slots=True)
class Claims:
    """Stock already spoken for, including other orders later in a wave."""

    quantities: dict[StockKey, int] = field(default_factory=dict)
    by_order: dict[str, list[tuple[StockKey, int]]] = field(default_factory=dict)

    @classmethod
    def from_reservations(cls, tx: Transaction) -> Claims:
        claims = cls()
        for row in tx.query_all(
            "SELECT o.customer_id, r.order_id, r.location_id, r.item_id, r.lot_id, "
            "r.quantity_milli "
            "FROM reservation r JOIN outbound_order o ON o.id = r.order_id"
        ):
            key = (
                str(row["customer_id"]),
                str(row["location_id"]),
                str(row["item_id"]),
                support.text_or_none(row["lot_id"]),
            )
            amount = int(row["quantity_milli"])
            claims.quantities[key] = claims.quantities.get(key, 0) + amount
            claims.by_order.setdefault(str(row["order_id"]), []).append((key, amount))
        return claims

    def release(self, order_id: str) -> None:
        """Replace just this order's holds with its new picks as we plan it."""
        for key, amount in self.by_order.pop(order_id, []):
            self.quantities[key] -= amount


def plan_order(
    tx: Transaction,
    *,
    order_id: str,
    strategy: Strategy = Strategy.FEFO,
    now: datetime | None = None,
    claims: Claims | None = None,
) -> Plan:
    """Propose picks for every line of an order, in line order.

    ``claims`` lets a caller plan several orders against one shelf: the stock a
    previous order promised is not offered again, which is what makes a wave plan
    honest about what one walk can actually collect.
    """
    order = orders.ensure_status(
        orders.require(tx, order_id), expected=OrderStatus.OPEN, purpose="allocation"
    )
    plan = Plan(order_id=order.id, strategy=strategy)
    if claims is None:
        claims = Claims.from_reservations(tx)
    claims.release(order.id)
    kinds = _kinds(tx)
    now = SystemClock().now() if now is None else now
    for line in orders.lines_of(tx, order.id):
        plan.lines.append(
            plan_line(
                tx,
                line=line,
                owner_id=order.customer_id,
                strategy=strategy,
                claimed=claims.quantities,
                kinds=kinds,
                now=now,
            )
        )
    return plan


def allocate(
    tx: Transaction, *, ids: IdFactory, clock: Clock, actor: str, order_id: str, strategy: Strategy
) -> Plan:
    """Replace this order's holds atomically only if the full request fits."""
    plan = plan_order(tx, order_id=order_id, strategy=strategy, now=clock.now())
    if not plan.is_covered:
        return plan
    tx.execute("DELETE FROM reservation WHERE order_id = ?", (order_id,))
    tx.executemany(
        "INSERT INTO reservation (order_id, line_no, item_id, location_id, lot_id, quantity_milli) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [
            (
                order_id,
                pick.line_no,
                pick.item_id,
                pick.location_id,
                pick.lot_id,
                pick.quantity.milli,
            )
            for line in plan.lines
            for pick in line.picks
        ],
    )
    audit.record(
        tx,
        ids=ids,
        clock=clock,
        actor=actor,
        action="allocate",
        entity="outbound_order",
        entity_id=order_id,
        detail={"quantity": plan.free.format(), "strategy": strategy.value},
    )
    return plan
