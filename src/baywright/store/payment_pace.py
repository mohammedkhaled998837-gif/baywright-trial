"""How long each customer takes to pay, measured from the day the bill went out.

An overdue page says what is late now. It does not say who is slow: a customer with one big
bill a month past its due day and a customer who pays everything sixty days after the bill
arrives look the same on the day the list is printed, and only one of them is a problem with
the customer. Both days are on the record - the day the bill was issued and the day the money
arrived - and nothing subtracts them.

The measure is days from issue, not days past the due date, because the due date is a term
the warehouse set and the customer agreed to; the lag between the bill and the money is what
the customer actually does. A payment made before the bill was issued is a prepayment and
counts as no days at all rather than a negative one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import support, warehouse

MAX_ROWS: Final[int] = 500

PAID: Final[str] = (
    "SELECT bill.number AS number, COALESCE(partner.code, '') AS customer, "
    "bill.issued_at AS issued_at, payment.paid_at AS paid_at, payment.amount_cents AS cents "
    "FROM invoice_payment payment "
    "JOIN invoice bill ON bill.id = payment.invoice_id "
    "LEFT JOIN partner ON partner.id = bill.customer_id "
    "ORDER BY payment.paid_at DESC, bill.number LIMIT ?"
)


@dataclass(frozen=True, slots=True)
class PaymentPace:
    """One payment, and the days between the bill going out and the money arriving."""

    invoice: str
    customer: str
    issued_on: date
    paid_on: date
    amount: Money

    @property
    def days(self) -> int:
        """How many whole days the customer took, counted from the day of issue."""
        return max(0, (self.paid_on - self.issued_on).days)


@dataclass(frozen=True, slots=True)
class CustomerPace:
    """One customer's payments added up: how many, how slow, and how much."""

    customer: str
    payments: int
    days: int
    worst_days: int
    amount: Money


def payments(tx: Transaction) -> list[PaymentPace]:
    """Every payment received, the slowest first."""
    support.check_page_size(MAX_ROWS)
    offset = warehouse.offset_hours(tx)
    rows = tx.query_all(PAID, (MAX_ROWS,))
    found = [
        PaymentPace(
            invoice=str(row["number"]),
            customer=str(row["customer"]),
            issued_on=day_of(from_text(str(row["issued_at"])), offset_hours=offset),
            paid_on=day_of(from_text(str(row["paid_at"])), offset_hours=offset),
            amount=Money(int(row["cents"])),
        )
        for row in rows
    ]
    return sorted(found, key=lambda row: (-row.days, row.invoice))


def by_customer(tx: Transaction) -> list[CustomerPace]:
    """The same payments per customer, the slowest average first."""
    running: dict[str, list[int]] = {}
    for payment in payments(tx):
        row = running.setdefault(payment.customer, [0, 0, 0, 0])
        row[0] += 1
        row[1] += payment.days
        row[2] = max(row[2], payment.days)
        row[3] += payment.amount.cents
    found = [
        CustomerPace(
            customer=customer,
            payments=counts[0],
            days=counts[1] // counts[0],
            worst_days=counts[2],
            amount=Money(counts[3]),
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.days, row.customer))
