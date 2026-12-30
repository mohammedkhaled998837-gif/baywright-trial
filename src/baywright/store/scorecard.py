"""One customer's year in a row: what they bought, what they paid, and how they behaved.

Every page in the money reports answers one question about the whole book, and a customer
who is quiet in one is loud in another - the one who pays slowly, the one whose orders keep
arriving short, the one who disputes every bill. Reading four pages to answer "what is this
customer like?" is how a decision gets made on the loudest number instead of the whole row.

So this gathers the facts each report already owns into one line per customer: what was
billed, what came in, how many orders shipped and how well they were filled, how long they
take to pay, what was charged after issue, and what is still open against the limit. Nothing
is recomputed here; if a figure is wrong, it is wrong in the report that owns it, and fixing
it there fixes this page too.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.spec.enums import PartnerRole
from baywright.store import ar, cash, dso, fees, invoicing, partners, reports

MAX_PARTNERS: Final[int] = 500

DEFAULT_MONTHS: Final[int] = 12


@dataclass(frozen=True, slots=True)
class Scorecard:
    """One customer's standing over the window, as one row."""

    customer: str
    name: str
    billed: Money
    received: Money
    orders: int
    fill_rate: float
    days_to_pay: int | None
    charged_after_issue: Money
    open_now: Money
    limit: Money | None
    held: bool


def _billed_by_customer(tx: Transaction, *, since: date) -> dict[str, Money]:
    """What each customer was billed inside the window."""
    totals: dict[str, int] = {}
    for invoice in invoicing.list_invoices(tx, limit=500):
        if invoice.voided_at is not None:
            continue
        if invoice.period_start < since:
            continue
        code = invoice.customer_code or ""
        totals[code] = totals.get(code, 0) + invoice.total.cents
    return {code: Money(cents) for code, cents in totals.items()}


def report(tx: Transaction, *, as_of: date, months: int = DEFAULT_MONTHS) -> list[Scorecard]:
    """Every customer with activity in the window, the biggest buyer first."""
    if months < 1:
        raise ValueError("the window has to be at least one month")
    since = as_of - timedelta(days=months * 30)
    billed = _billed_by_customer(tx, since=since)
    money = {entry.customer: entry.received for entry in cash.by_customer(tx, since=since)}
    slow = {entry.customer: entry.days for entry in dso.by_customer(tx)}
    extra = {entry.customer: entry.amount for entry in fees.by_customer(tx)}
    # The fill window ends on the day after, because its end is exclusive: passing today
    # would leave out everything that shipped today, which on a live page is the most
    # interesting part of it.
    shipped = reports.fill_by_customer(tx, period_start=since, period_end=as_of + timedelta(days=1))
    filled = {entry.customer: entry.rate for entry in shipped}
    orders = {entry.customer: entry.orders for entry in shipped}
    open_now = {entry.customer: entry.open_money for entry in ar.by_customer(tx, as_of=as_of)}
    rows: list[Scorecard] = []
    for partner in partners.list_partners(tx, role=PartnerRole.CUSTOMER, limit=MAX_PARTNERS):
        code = partner.code
        bought = billed.get(code, Money(0))
        if bought.cents == 0 and code not in money and code not in open_now:
            continue
        rows.append(
            Scorecard(
                customer=code,
                name=partner.name,
                billed=bought,
                received=money.get(code, Money(0)),
                orders=orders.get(code, 0),
                fill_rate=filled.get(code, 0.0),
                days_to_pay=slow.get(code),
                charged_after_issue=extra.get(code, Money(0)),
                open_now=open_now.get(code, Money(0)),
                limit=partner.credit_limit,
                held=partner.credit_hold_at is not None,
            )
        )
    return sorted(rows, key=lambda row: (-row.billed.cents, row.customer))
