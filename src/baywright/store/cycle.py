"""How long an order takes from the day it was taken to the day it left, by customer.

Fill rate says whether the customer got what they asked for; this says how long they waited
for it. A warehouse can fill every order in full and still lose a customer by shipping on the
last day of the week every week, and nothing on the fill page would show it.

The clock starts when the order was taken and stops at the first shipment against it, both
read from the ledger and the order record. Orders that have not shipped are left out rather
than counted as slow: an order still in the building is not a measurement, it is a decision
somebody has not made yet.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.spec.enums import MoveKind, OrderStatus
from baywright.store import warehouse

SHIPMENT_REFERENCE: Final[str] = "order"


@dataclass(frozen=True, slots=True)
class CycleRow:
    """One shipped order's cycle: taken on this day, left on that one."""

    number: str
    customer: str
    taken_on: date
    shipped_on: date

    @property
    def days(self) -> int:
        """How many whole days the order sat in the building."""
        return max(0, (self.shipped_on - self.taken_on).days)


@dataclass(frozen=True, slots=True)
class CustomerCycle:
    """One customer's orders: how many shipped and how long they waited on average."""

    customer: str
    orders: int
    days: int
    worst_days: int


def rows(tx: Transaction) -> list[CycleRow]:
    """Every shipped order with the two days that bound its cycle."""
    shipped = tx.query_all(
        "SELECT o.number AS number, COALESCE(partner.code, '') AS customer, "
        "o.created_at AS taken_at, MIN(move.occurred_at) AS shipped_at "
        "FROM outbound_order o "
        "LEFT JOIN partner ON partner.id = o.customer_id "
        "JOIN stock_move move ON move.reference_type = ? AND move.reference_id = o.id "
        "AND move.kind = ? "
        "WHERE o.status = ? "
        "GROUP BY o.id, o.number, partner.code, o.created_at",
        (SHIPMENT_REFERENCE, MoveKind.SHIPMENT.value, OrderStatus.SHIPPED.value),
    )
    offset = warehouse.offset_hours(tx)
    return [
        CycleRow(
            number=str(row["number"]),
            customer=str(row["customer"]),
            taken_on=day_of(from_text(str(row["taken_at"])), offset_hours=offset),
            shipped_on=day_of(from_text(str(row["shipped_at"])), offset_hours=offset),
        )
        for row in shipped
    ]


def by_customer(tx: Transaction) -> list[CustomerCycle]:
    """Every customer who has had an order ship, the slowest first."""
    per_customer: dict[str, list[int]] = {}
    for row in rows(tx):
        per_customer.setdefault(row.customer, []).append(row.days)
    return sorted(
        [
            CustomerCycle(
                customer=customer,
                orders=len(days),
                days=sum(days) // len(days),
                worst_days=max(days),
            )
            for customer, days in per_customer.items()
        ],
        key=lambda entry: (-entry.days, entry.customer),
    )
