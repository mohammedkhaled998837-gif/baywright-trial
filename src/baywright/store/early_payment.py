"""Who pays before the day they were asked for, and by how long.

A lateness page measures the customers who are late. The other side of the same line is worth
having: a customer who pays a week early is financing the warehouse rather than the other way
round, and a book with many of them can carry longer terms than one without. The due day and the
day the money arrived are both stored, so the early ones are arithmetic nothing has counted.

The measure is days before the due day, and a payment made after it is not early and is not on the
page. A bill with no due date is left out, because there is no day to be early for.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import support

MAX_ROWS: Final[int] = 500

PAID: Final[str] = (
    "SELECT bill.number AS number, COALESCE(partner.code, '') AS customer, "
    "bill.due_on AS due_on, payment.paid_at AS paid_at, payment.amount_cents AS cents "
    "FROM invoice_payment payment "
    "JOIN invoice bill ON bill.id = payment.invoice_id "
    "LEFT JOIN partner ON partner.id = bill.customer_id "
    "WHERE bill.due_on IS NOT NULL "
    "ORDER BY payment.paid_at DESC, bill.number LIMIT ?"
)


@dataclass(frozen=True, slots=True)
class EarlyPayment:
    """One payment that arrived before the day it was due."""

    invoice: str
    customer: str
    due_on: date
    paid_on: date
    amount: Money

    @property
    def days_early(self) -> int:
        """How many whole days before the due day the money arrived."""
        return max(0, (self.due_on - self.paid_on).days)


@dataclass(frozen=True, slots=True)
class CustomerEarly:
    """One customer's early payments: how many and how early on average."""

    customer: str
    payments: int
    days: int
    amount: Money


def payments(tx: Transaction) -> list[EarlyPayment]:
    """Every early payment, the earliest first."""
    support.check_page_size(MAX_ROWS)
    rows = tx.query_all(PAID, (MAX_ROWS,))
    found = [
        EarlyPayment(
            invoice=str(row["number"]),
            customer=str(row["customer"]),
            due_on=date.fromisoformat(str(row["due_on"])),
            paid_on=from_text(str(row["paid_at"])).date(),
            amount=Money(int(row["cents"])),
        )
        for row in rows
    ]
    early = [row for row in found if row.days_early > 0]
    return sorted(early, key=lambda row: (-row.days_early, row.invoice))


def by_customer(tx: Transaction) -> list[CustomerEarly]:
    """The same payments per customer, the earliest average first."""
    running: dict[str, list[int]] = {}
    for payment in payments(tx):
        row = running.setdefault(payment.customer, [0, 0, 0])
        row[0] += 1
        row[1] += payment.days_early
        row[2] += payment.amount.cents
    found = [
        CustomerEarly(
            customer=customer,
            payments=counts[0],
            days=counts[1] // counts[0],
            amount=Money(counts[2]),
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.days, row.customer))
