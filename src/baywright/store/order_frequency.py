"""How often each customer orders, and how big the orders are.

A customer who orders once a month in one big order and a customer who orders weekly in small
ones are the same revenue and a different warehouse: one wants a delivery slot, the other wants
a lot of picks. Nothing on the revenue page says which, and the picking cost sits in the second.

So this counts the orders each customer placed inside a window and divides what they ordered by
them. It reads the order book rather than the ledger, because the question is what the customer
asked for, not what the warehouse managed to send - the fill rate page answers that.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.quantity import Quantity
from baywright.spec.enums import PartnerRole
from baywright.store import orders, partners, warehouse
from baywright.store.history import historical

DEFAULT_WINDOW_DAYS: Final[int] = 90


@dataclass(frozen=True, slots=True)
class CustomerFrequency:
    """One customer's order rhythm in a window."""

    customer: str
    name: str
    orders: int
    quantity: Quantity
    last_order: date | None

    @property
    def average(self) -> Quantity:
        """How much of the item goes out per order on average."""
        if self.orders == 0:
            return Quantity(0)
        return Quantity(self.quantity.milli // self.orders)


@historical
def report(
    tx: Transaction, *, as_of: date, window_days: int = DEFAULT_WINDOW_DAYS
) -> list[CustomerFrequency]:
    """Every customer who ordered inside the window, the most frequent first."""
    since = as_of.toordinal() - window_days
    codes = partners.codes_by_id(tx)
    buckets: dict[str, dict[str, object]] = {}
    for order in orders.list_orders(tx):
        day = warehouse.calendar_day(tx, order.created_at)
        if day.toordinal() < since:
            continue
        code = codes.get(order.customer_id)
        if code is None:
            continue
        bucket = buckets.setdefault(code, {"orders": 0, "milli": 0, "last": day})
        bucket["orders"] = int(bucket["orders"]) + 1  # type: ignore[call-overload]
        for line in orders.lines_of(tx, order.id):
            bucket["milli"] = int(bucket["milli"]) + line.quantity.milli  # type: ignore[call-overload]
        last = bucket["last"]
        if isinstance(last, date) and day > last:
            bucket["last"] = day
    names = {
        partner.code: partner.name
        for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER)
    }
    return sorted(
        [
            CustomerFrequency(
                customer=code,
                name=names.get(code, code),
                orders=int(bucket["orders"]),  # type: ignore[call-overload]
                quantity=Quantity(int(bucket["milli"])),  # type: ignore[call-overload]
                last_order=bucket["last"] if isinstance(bucket["last"], date) else None,
            )
            for code, bucket in buckets.items()
        ],
        key=lambda row: (-row.orders, row.customer),
    )
