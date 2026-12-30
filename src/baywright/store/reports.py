"""Reports read from the ledger: what the warehouse promised and what it sent.

A report here never stores a number. Every figure is a sum over moves and
documents, so a report cannot disagree with the ledger it describes, and running
it twice on the same data gives the same answer.

The fill rate is the one that matters most to a customer: of everything that was
ordered in a period, how much actually left the building. It is computed from the
shipment moves the ledger recorded, not from the order lines, because a line says
what was asked for and a move says what was sent.

The window is the shipment's own timestamp, not the order's last update. A
shipment happened on a day, and a report for that day has to say so: editing an
order's note a month later must not move last month's shipment into this month.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import MoveKind, OrderStatus

SHIPMENT_REFERENCE: str = "order"


@dataclass(frozen=True, slots=True)
class OrderFill:
    """One shipped order: what it asked for and what it sent."""

    order_id: str
    number: str
    ordered: Quantity
    shipped: Quantity

    @property
    def rate(self) -> float:
        """The share of the order that shipped, between 0 and 1."""
        if self.ordered.is_zero():
            return 0.0
        return self.shipped.milli / self.ordered.milli


@dataclass(frozen=True, slots=True)
class Occupancy:
    """One location and how full it is."""

    code: str
    kind: str
    capacity: Quantity
    used: Quantity

    @property
    def free(self) -> Quantity:
        """The space nothing is standing in."""
        return Quantity(max(0, self.capacity.milli - self.used.milli))

    @property
    def utilisation(self) -> float:
        """How much of the capacity is in use, between 0 and 1."""
        if self.capacity.is_zero():
            return 0.0
        return self.used.milli / self.capacity.milli


@dataclass(frozen=True, slots=True)
class FillReport:
    """Every order that shipped in a window, and the total fill rate."""

    period_start: date
    period_end: date
    orders: list[OrderFill]

    @property
    def ordered(self) -> Quantity:
        """Everything the shipped orders asked for."""
        return Quantity(sum(order.ordered.milli for order in self.orders))

    @property
    def shipped(self) -> Quantity:
        """Everything those orders actually sent."""
        return Quantity(sum(order.shipped.milli for order in self.orders))

    @property
    def rate(self) -> float:
        """The share of everything ordered that shipped."""
        if self.ordered.is_zero():
            return 0.0
        return self.shipped.milli / self.ordered.milli


def _window(period_start: date, period_end: date) -> tuple[datetime, datetime]:
    """The half-open instant range a period of days covers, in UTC."""
    return (
        datetime.combine(period_start, time.min, tzinfo=timezone.utc),
        datetime.combine(period_end, time.min, tzinfo=timezone.utc),
    )


def fill_rate(tx: Transaction, *, period_start: date, period_end: date) -> FillReport:
    """Price nothing and store nothing: read what shipped between two days."""
    start, end = _window(period_start, period_end)
    rows = tx.query_all(
        "SELECT o.id AS id, o.number AS number, "
        "COALESCE((SELECT SUM(line.quantity_milli) FROM order_line line "
        "WHERE line.order_id = o.id), 0) AS ordered_milli, "
        "COALESCE((SELECT -SUM(move.quantity_milli) FROM stock_move move "
        "WHERE move.kind = ? AND move.reference_type = ? AND move.reference_id = o.id), 0) "
        "AS shipped_milli "
        "FROM outbound_order o "
        "WHERE o.status = ? AND EXISTS ("
        "SELECT 1 FROM stock_move shipped WHERE shipped.kind = ? "
        "AND shipped.reference_type = ? AND shipped.reference_id = o.id "
        "AND shipped.occurred_at >= ? AND shipped.occurred_at < ?) "
        "ORDER BY o.number",
        (
            MoveKind.SHIPMENT.value,
            SHIPMENT_REFERENCE,
            OrderStatus.SHIPPED.value,
            MoveKind.SHIPMENT.value,
            SHIPMENT_REFERENCE,
            start.isoformat(),
            end.isoformat(),
        ),
    )
    orders = [
        OrderFill(
            order_id=str(row["id"]),
            number=str(row["number"]),
            ordered=Quantity(int(row["ordered_milli"])),
            shipped=Quantity(int(row["shipped_milli"])),
        )
        for row in rows
    ]
    return FillReport(period_start=period_start, period_end=period_end, orders=orders)


@dataclass(frozen=True, slots=True)
class CustomerFill:
    """One customer's orders in a period: what they asked for and what left."""

    customer: str
    orders: int
    ordered: Quantity
    shipped: Quantity

    @property
    def rate(self) -> float:
        """The share of what this customer ordered that actually shipped."""
        if self.ordered.is_zero():
            return 0.0
        return self.shipped.milli / self.ordered.milli


def fill_by_customer(
    tx: Transaction, *, period_start: date, period_end: date
) -> list[CustomerFill]:
    """The same window, one line per customer, the worst served first.

    The overall fill rate hides the customer who never gets a full order while everybody
    else does, and that customer is the one who leaves. Grouping by customer turns the one
    number into a list of relationships, and sorting by rate puts the ones to ring at the top.
    """
    start, end = _window(period_start, period_end)
    rows = tx.query_all(
        "SELECT COALESCE(partner.code, '') AS customer, COUNT(*) AS orders, "
        "SUM((SELECT SUM(line.quantity_milli) FROM order_line line "
        "WHERE line.order_id = o.id)) AS ordered_milli, "
        "SUM((SELECT -SUM(move.quantity_milli) FROM stock_move move "
        "WHERE move.kind = ? AND move.reference_type = ? AND move.reference_id = o.id)) "
        "AS shipped_milli "
        "FROM outbound_order o LEFT JOIN partner ON partner.id = o.customer_id "
        "WHERE o.status = ? AND EXISTS ("
        "SELECT 1 FROM stock_move shipped WHERE shipped.kind = ? "
        "AND shipped.reference_type = ? AND shipped.reference_id = o.id "
        "AND shipped.occurred_at >= ? AND shipped.occurred_at < ?) "
        "GROUP BY COALESCE(partner.code, '')",
        (
            MoveKind.SHIPMENT.value,
            SHIPMENT_REFERENCE,
            OrderStatus.SHIPPED.value,
            MoveKind.SHIPMENT.value,
            SHIPMENT_REFERENCE,
            start.isoformat(),
            end.isoformat(),
        ),
    )
    found = [
        CustomerFill(
            customer=str(row["customer"]),
            orders=int(row["orders"]),
            ordered=Quantity(int(row["ordered_milli"] or 0)),
            shipped=Quantity(int(row["shipped_milli"] or 0)),
        )
        for row in rows
    ]
    return sorted(found, key=lambda entry: (entry.rate, entry.customer))


def occupancy(tx: Transaction) -> list[Occupancy]:
    """How full every location is, fullest first.

    The used quantity is a sum over the ledger, so an occupancy figure cannot
    disagree with `bay stock on-hand`; a location holding more than its capacity
    reports its real fill and no free space rather than a negative one.
    """
    rows = tx.query_all(
        "SELECT location.code AS code, location.kind AS kind, "
        "location.capacity_milli AS capacity_milli, "
        "COALESCE((SELECT SUM(held.quantity_milli) FROM stock_on_hand held "
        "WHERE held.location_id = location.id), 0) AS used_milli "
        "FROM location ORDER BY location.aisle, location.bay, location.level, location.code"
    )
    found = [
        Occupancy(
            code=str(row["code"]),
            kind=str(row["kind"]),
            capacity=Quantity(int(row["capacity_milli"])),
            used=Quantity(int(row["used_milli"])),
        )
        for row in rows
    ]
    found.sort(key=lambda place: (-place.utilisation, place.code))
    return found
