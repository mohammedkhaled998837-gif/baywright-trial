"""What is expected to arrive, week by week, from the bills already issued.

Treasury does not ask "how much is owed" - it asks "how much is due in the next four
weeks", because that is the money that can be planned against. This reads the due date on
every open bill, puts it in the week it falls due, and reports the weeks in order, with
everything already past its date collected into one row at the front.

Disputed bills are left out and counted separately: a customer who says the bill is wrong
is not going to pay it on the day it falls due, and a forecast that counts them is a
forecast that will be wrong in the direction that hurts. A bill with no due date is not in
the forecast either, for the same reason it is not overdue: nobody agreed a date.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import balance, invoicing
from baywright.store.history import historical

PAST_DUE: str = "past due"


@dataclass(frozen=True, slots=True)
class WeekDue:
    """One week of expected receipts, or everything already past its date."""

    label: str
    starts_on: date | None
    ends_on: date | None
    invoices: int
    due: Money


@dataclass(frozen=True, slots=True)
class Forecast:
    """The weeks ahead, and what was left out of them and why."""

    weeks: list[WeekDue]
    disputed: Money
    no_due_date: Money
    currency: str


@dataclass(frozen=True, slots=True)
class CustomerForecast:
    """What one customer is expected to pay inside the window."""

    customer: str
    invoices: int
    due: Money


@historical
def by_customer(tx: Transaction, *, as_of: date, weeks: int = 4) -> list[CustomerForecast]:
    """Expected receipts per customer inside the window, the biggest first.

    Same rules as the week-by-week report: a disputed bill and a bill with no due date are
    left out, because neither is money anybody can plan against.
    """
    if weeks < 1:
        raise ConflictError("a forecast covers at least one week", weeks=weeks)
    end = as_of + timedelta(days=weeks * 7)
    totals: dict[str, list[int]] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None or invoice.disputed_at is not None:
            continue
        if invoice.due_on is None:
            continue
        due_on = date.fromisoformat(invoice.due_on)
        if not as_of <= due_on < end:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents <= 0:
            continue
        bucket = totals.setdefault(invoice.customer_code or "", [0, 0])
        bucket[0] += 1
        bucket[1] += owed.cents
    return sorted(
        [
            CustomerForecast(customer=code, invoices=count, due=Money(cents))
            for code, (count, cents) in totals.items()
        ],
        key=lambda entry: (-entry.due.cents, entry.customer),
    )


@historical
def by_week(tx: Transaction, *, as_of: date, weeks: int = 4) -> Forecast:
    """Expected receipts for the next ``weeks`` weeks, starting from ``as_of``."""
    if weeks < 1:
        raise ConflictError("a forecast covers at least one week", weeks=weeks)
    currency = ""
    buckets: dict[int, list[int]] = {-1: [0, 0]}
    for index in range(weeks):
        buckets[index] = [0, 0]
    disputed = 0
    undated = 0
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents <= 0:
            continue
        currency = currency or invoice.currency
        if invoice.disputed_at is not None:
            disputed += owed.cents
            continue
        if invoice.due_on is None:
            undated += owed.cents
            continue
        due_on = date.fromisoformat(invoice.due_on)
        offset = (due_on - as_of).days
        bucket = -1 if offset < 0 else min(offset // 7, weeks - 1)
        if offset >= weeks * 7:
            # Beyond the horizon: not in this forecast, and not a surprise either.
            continue
        buckets[bucket][0] += 1
        buckets[bucket][1] += owed.cents
    rows: list[WeekDue] = []
    count, cents = buckets[-1]
    if count:
        rows.append(
            WeekDue(label=PAST_DUE, starts_on=None, ends_on=None, invoices=count, due=Money(cents))
        )
    for index in range(weeks):
        count, cents = buckets[index]
        starts_on = as_of + timedelta(days=7 * index)
        rows.append(
            WeekDue(
                label=f"{starts_on.isoformat()}",
                starts_on=starts_on,
                ends_on=starts_on + timedelta(days=6),
                invoices=count,
                due=Money(cents),
            )
        )
    return Forecast(
        weeks=rows,
        disputed=Money(disputed),
        no_due_date=Money(undated),
        currency=currency,
    )
