"""The customers who have stopped: no order, no money, for long enough to notice.

A book that only reports what is owed cannot see the customer who owes nothing because they
stopped buying. They are the cheapest sale in the warehouse - they already know the place,
the paperwork is done and nobody has to be qualified - and they are invisible in every
receivables page, because a customer with no orders and no bills leaves no trace in either.

So this reads the two dates that say whether a relationship is alive: the last order taken
and the last payment received. A customer is quiet when both are older than the window, and
the money they used to bring is the figure worth putting beside the name - not what they owe
now, which is nothing, but what a year of their orders came to, so the call has a size.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.spec.enums import PartnerRole
from baywright.store import ar, invoicing, orders, partners, payments

MAX_PARTNERS: Final[int] = 500
MAX_ORDERS: Final[int] = 500
MAX_INVOICES: Final[int] = 500

DEFAULT_QUIET_DAYS: Final[int] = 90


@dataclass(frozen=True, slots=True)
class DormantCustomer:
    """One customer who has gone quiet, with the dates that say so."""

    customer: str
    name: str
    last_order: date | None
    last_payment: date | None
    quiet_days: int | None
    billed_last_year: Money
    open_money: Money


def _order_dates(tx: Transaction) -> dict[str, date]:
    """The day of the newest order per customer code."""
    codes = partners.codes_by_id(tx, limit=MAX_PARTNERS)
    dates: dict[str, date] = {}
    for order in orders.list_orders(tx, limit=MAX_ORDERS):
        code = codes.get(order.customer_id)
        if code is None:
            continue
        day = order.created_at.date()
        current = dates.get(code)
        if current is None or day > current:
            dates[code] = day
    return dates


def _billed_since(tx: Transaction, *, as_of: date, days: int = 365) -> dict[str, Money]:
    """What each customer was billed inside the window, to size the call."""
    since = as_of.toordinal() - days
    totals: dict[str, int] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_INVOICES):
        if invoice.voided_at is not None:
            continue
        if invoice.period_start.toordinal() < since:
            continue
        code = invoice.customer_code or ""
        totals[code] = totals.get(code, 0) + invoice.total.cents
    return {code: Money(cents) for code, cents in totals.items()}


def _open_money(tx: Transaction, *, as_of: date) -> dict[str, Money]:
    """What each customer still owes, so a dormant customer's debt is not hidden."""
    return {book.customer: book.open_money for book in ar.by_customer(tx, as_of=as_of)}


def report(
    tx: Transaction, *, as_of: date, quiet_days: int = DEFAULT_QUIET_DAYS
) -> list[DormantCustomer]:
    """Every customer whose last order and last payment are both older than the window."""
    order_dates = _order_dates(tx)
    billed = _billed_since(tx, as_of=as_of)
    owed = _open_money(tx, as_of=as_of)
    found: list[DormantCustomer] = []
    for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER, limit=MAX_PARTNERS):
        last_order = order_dates.get(partner.code)
        last_payment = payments.last_for_customer(tx, customer=partner.code)
        newest = max(
            [day for day in (last_order, last_payment) if day is not None],
            default=None,
        )
        quiet = None if newest is None else max(0, (as_of - newest).days)
        if quiet is not None and quiet < quiet_days:
            continue
        found.append(
            DormantCustomer(
                customer=partner.code,
                name=partner.name,
                last_order=last_order,
                last_payment=last_payment,
                quiet_days=quiet,
                billed_last_year=billed.get(partner.code, Money(0)),
                open_money=owed.get(partner.code, Money(0)),
            )
        )
    return sorted(
        found,
        key=lambda entry: (-entry.billed_last_year.cents, -(entry.quiet_days or 0), entry.customer),
    )
