"""How late the money arrives, measured against the day it was due.

The payment-pace page measures days from the bill going out; that answers how long a customer
takes and says nothing about whether they broke their word, because the terms are the promise. The
difference between the day money arrived and the day it was due is the only number that separates a
customer who pays on sixty-day terms in sixty days from one who pays on thirty-day terms in sixty.

A bill with no due date is left out: no terms recorded means nobody promised anything, and counting
it as late would be inventing a deadline the customer never agreed to. A payment that arrived early
counts as no days late, because the page is about lateness and not about how much notice was given.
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
class LatePayment:
    """One payment and how many days after the due day it arrived."""

    invoice: str
    customer: str
    due_on: date
    paid_on: date
    amount: Money

    @property
    def days_late(self) -> int:
        """How many whole days after the due day the money arrived; early is zero."""
        return max(0, (self.paid_on - self.due_on).days)


@dataclass(frozen=True, slots=True)
class CustomerLateness:
    """One customer's payments and how late they were on average."""

    customer: str
    payments: int
    days: int
    worst_days: int


def payments(tx: Transaction) -> list[LatePayment]:
    """Every payment on a bill with a due date, the latest first."""
    support.check_page_size(MAX_ROWS)
    rows = tx.query_all(PAID, (MAX_ROWS,))
    found = [
        LatePayment(
            invoice=str(row["number"]),
            customer=str(row["customer"]),
            due_on=date.fromisoformat(str(row["due_on"])),
            paid_on=from_text(str(row["paid_at"])).date(),
            amount=Money(int(row["cents"])),
        )
        for row in rows
    ]
    return sorted(found, key=lambda row: (-row.days_late, row.invoice))


def by_customer(tx: Transaction) -> list[CustomerLateness]:
    """The same payments per customer, the latest average first."""
    running: dict[str, list[int]] = {}
    for payment in payments(tx):
        row = running.setdefault(payment.customer, [0, 0, 0])
        row[0] += 1
        row[1] += payment.days_late
        row[2] = max(row[2], payment.days_late)
    found = [
        CustomerLateness(
            customer=customer,
            payments=counts[0],
            days=counts[1] // counts[0],
            worst_days=counts[2],
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.days, row.customer))
