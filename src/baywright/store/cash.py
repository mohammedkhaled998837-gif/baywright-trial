"""When the money actually moved: receipts, credits and write-offs by their own month.

The revenue report groups by the month of the invoice, which answers "of what we billed
in March, how much has come in". This answers the other question - "how much money
arrived in March" - and the two are different on purpose: a March bill paid in June is
March revenue and June cash, and a business that reads only one of them is either
planning against money it does not have or worrying about a month that was already paid.

Every row is dated by the column that says when it happened, never by the day it was
typed: a payment carries the day it arrived, a credit the day it was agreed, a write-off
the day it was given up on.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import warehouse

# One query per kind, unioned: the three tables have different stamp columns, and a
# single statement keeps the months consistent instead of merging three dicts in Python.
# The three tables have different stamp columns, so they are unioned into one shape and
# grouped once. ``invoice_id`` rides along so a customer filter can join the invoice
# without a second pass over the same rows.
CASH_SQL: Final[str] = """
SELECT substr(date(stamp, ?), 1, 7) AS month, kind AS kind,
       SUM(amount_cents) AS cents, COUNT(*) AS rows
FROM (
    SELECT paid_at AS stamp, 'received' AS kind, amount_cents, invoice_id FROM invoice_payment
    UNION ALL
    SELECT occurred_at, 'received', -cents, invoice_id FROM action_entry
    WHERE kind IN ('refund','cancel-payment','cancel-refund')
    UNION ALL
    SELECT credited_at AS stamp, 'credited' AS kind, amount_cents, invoice_id FROM invoice_credit
    WHERE invoice_id IN (SELECT id FROM invoice WHERE voided_at IS NULL)
    UNION ALL
    SELECT written_off_at AS stamp, 'written_off' AS kind, amount_cents, invoice_id
      FROM invoice_writeoff
)
{where}
GROUP BY month, kind
ORDER BY month
"""

CUSTOMER_WHERE: Final[str] = (
    "WHERE invoice_id IN (SELECT invoice.id FROM invoice "
    "JOIN partner ON partner.id = invoice.customer_id WHERE partner.code = ?)"
)


@dataclass(frozen=True, slots=True)
class MonthCash:
    """One month of money movement, in the month it happened."""

    month: str
    received: Money
    credited: Money
    written_off: Money
    movements: int


def monthly(
    tx: Transaction, *, since: date | None = None, customer: str | None = None
) -> list[MonthCash]:
    """Every month with a payment, credit or write-off, oldest first.

    ``customer`` narrows the report to one partner's bills: the same rows, filtered by
    the invoice they belong to, so a customer's cash and the warehouse's cash are the
    same figures added up differently.
    """
    totals: dict[str, dict[str, int]] = {}
    offset = warehouse.offset_hours(tx)
    where = "" if customer is None else CUSTOMER_WHERE
    parameters: tuple[str, ...] = (f"{offset:+d} hours",)
    if customer is not None:
        parameters = parameters + (customer,)
    for row in tx.query_all(CASH_SQL.format(where=where), parameters):
        month = str(row["month"])
        if since is not None and month < f"{since.year:04d}-{since.month:02d}":
            continue
        bucket = totals.setdefault(
            month, {"received": 0, "credited": 0, "written_off": 0, "rows": 0}
        )
        bucket[str(row["kind"])] += int(row["cents"])
        bucket["rows"] += int(row["rows"])
    return [
        MonthCash(
            month=month,
            received=Money(values["received"]),
            credited=Money(values["credited"]),
            written_off=Money(values["written_off"]),
            movements=values["rows"],
        )
        for month, values in sorted(totals.items())
    ]


CUSTOMER_SQL: Final[str] = """
SELECT partner.code AS customer, kind AS kind, SUM(amount_cents) AS cents, COUNT(*) AS rows
FROM (
    SELECT paid_at AS stamp, 'received' AS kind, amount_cents, invoice_id FROM invoice_payment
    UNION ALL
    SELECT occurred_at, 'received', -cents, invoice_id FROM action_entry
    WHERE kind IN ('refund','cancel-payment','cancel-refund')
    UNION ALL
    SELECT credited_at AS stamp, 'credited' AS kind, amount_cents, invoice_id FROM invoice_credit
    WHERE invoice_id IN (SELECT id FROM invoice WHERE voided_at IS NULL)
    UNION ALL
    SELECT written_off_at AS stamp, 'written_off' AS kind, amount_cents, invoice_id
      FROM invoice_writeoff
)
JOIN invoice ON invoice.id = invoice_id
JOIN partner ON partner.id = invoice.customer_id
WHERE substr(date(stamp, ?), 1, 7) >= ?
GROUP BY customer, kind
ORDER BY customer
"""


@dataclass(frozen=True, slots=True)
class CustomerCash:
    """One customer's money for the window, whichever way it moved."""

    customer: str
    received: Money
    credited: Money
    written_off: Money
    movements: int


def by_customer(tx: Transaction, *, since: date | None = None) -> list[CustomerCash]:
    """Who paid, who was credited and who was written off, biggest receipt first.

    The same three tables as the monthly report, grouped by the customer on the invoice
    instead of the month on the stamp: one answers "when did the money move" and this
    answers "whose money was it", and neither is a different set of rows.
    """
    start = "0000-01" if since is None else f"{since.year:04d}-{since.month:02d}"
    totals: dict[str, dict[str, int]] = {}
    offset = warehouse.offset_hours(tx)
    for row in tx.query_all(CUSTOMER_SQL, (f"{offset:+d} hours", start)):
        bucket = totals.setdefault(
            str(row["customer"]),
            {"received": 0, "credited": 0, "written_off": 0, "rows": 0},
        )
        bucket[str(row["kind"])] += int(row["cents"])
        bucket["rows"] += int(row["rows"])
    found = [
        CustomerCash(
            customer=customer,
            received=Money(values["received"]),
            credited=Money(values["credited"]),
            written_off=Money(values["written_off"]),
            movements=values["rows"],
        )
        for customer, values in totals.items()
    ]
    return sorted(found, key=lambda entry: (-entry.received.cents, entry.customer))
