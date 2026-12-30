"""Who the customers are this month: new ones, returning ones, and the ones who left.

A revenue page says how much was billed; it does not say whether the book is growing or being
replaced. Ten orders from ten new customers and ten orders from the same customer every month
are the same number on a revenue report and completely different businesses.

So this dates each customer's first order, counts the ones whose first order fell in each
month, and counts the ones who ordered that month having ordered before. A customer whose
first order is older than the window and who did not order inside it is not counted as lost -
one quiet month is a holiday, not a departure - but the last order day is carried, so the
question can be answered by whoever is looking at it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of
from baywright.db.connection import Transaction
from baywright.spec.enums import PartnerRole
from baywright.store import orders, partners, warehouse

MAX_PARTNERS: Final[int] = 500
MAX_ORDERS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CustomerAge:
    """One customer's first and last order, and how many orders they placed."""

    customer: str
    name: str
    first_order: date | None
    last_order: date | None
    orders: int


@dataclass(frozen=True, slots=True)
class BaseMonth:
    """One month of the customer base: how many were new and how many came back."""

    month: str
    new_customers: int
    returning: int


def _history(tx: Transaction) -> dict[str, list[date]]:
    """Every customer's order days, oldest first."""
    offset = warehouse.offset_hours(tx)
    codes = partners.codes_by_id(tx, limit=MAX_PARTNERS)
    found: dict[str, list[date]] = {}
    for order in orders.list_orders(tx, limit=MAX_ORDERS):
        code = codes.get(order.customer_id)
        if code is None:
            continue
        found.setdefault(code, []).append(day_of(order.created_at, offset_hours=offset))
    return {code: sorted(days) for code, days in found.items()}


def ages(tx: Transaction) -> list[CustomerAge]:
    """Every customer who has ever ordered, the newest relationship first."""
    history = _history(tx)
    rows: list[CustomerAge] = []
    for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER, limit=MAX_PARTNERS):
        days = history.get(partner.code)
        rows.append(
            CustomerAge(
                customer=partner.code,
                name=partner.name,
                first_order=None if not days else days[0],
                last_order=None if not days else days[-1],
                orders=0 if not days else len(days),
            )
        )
    return sorted(
        rows,
        key=lambda row: (row.first_order is None, row.first_order or date.max, row.customer),
        reverse=True,
    )


def monthly(tx: Transaction) -> list[BaseMonth]:
    """Each month's new customers and returning ones, oldest month first.

    A month's returning count is the customers who ordered in it and had ordered before,
    which is why the history is read as whole lists rather than month by month: the first
    order is what makes the difference, and it can be years earlier.
    """
    history = _history(tx)
    months: dict[str, dict[str, int]] = {}
    for days in history.values():
        ordered = sorted({f"{day.year:04d}-{day.month:02d}" for day in days})
        for index, month in enumerate(ordered):
            bucket = months.setdefault(month, {"new": 0, "returning": 0})
            if index == 0:
                bucket["new"] += 1
            else:
                bucket["returning"] += 1
    return [
        BaseMonth(month=month, new_customers=counts["new"], returning=counts["returning"])
        for month, counts in sorted(months.items())
    ]
