"""How long a bill was chased before the warehouse gave up on it.

A write-off is the end of a collection, and the days between the bill going out and the money
being given up are the days somebody spent chasing it. Both days are on the record - the issue
day on the bill, the day on the write-off - and nothing subtracts them, so a book that gives up
in three months and a book that gives up in three weeks look the same on the write-off list.

The measure is per customer as well as per write-off, because a customer whose bills are given up
on within days was never really a customer: the decision was made late, not the money lost late.
A write-off against a bill that is no longer live is left out for the same reason its money is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing, warehouse, writeoff

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class WriteOffLag:
    """One write-off, and the days between the bill and giving up on it."""

    invoice: str
    customer: str
    issued_on: date
    given_up_on: date
    amount: Money

    @property
    def days(self) -> int:
        """How many whole days the money was chased before it was given up."""
        return max(0, (self.given_up_on - self.issued_on).days)


@dataclass(frozen=True, slots=True)
class CustomerWriteOff:
    """One customer's write-offs added up: how many, how long, and how much."""

    customer: str
    write_offs: int
    days: int
    worst_days: int
    amount: Money


def _bills(tx: Transaction) -> dict[str, tuple[str, date]]:
    """Each live bill's number, its customer and the day it was issued."""
    offset = warehouse.offset_hours(tx)
    return {
        invoice.number: (
            invoice.customer_code or "",
            day_of(from_text(invoice.issued_at), offset_hours=offset),
        )
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None
    }


def write_offs(tx: Transaction) -> list[WriteOffLag]:
    """Every write-off on a live bill, the one chased longest first."""
    offset = warehouse.offset_hours(tx)
    bills = _bills(tx)
    found: list[WriteOffLag] = []
    for given_up in writeoff.writeoffs(tx, limit=MAX_ROWS):
        known = bills.get(given_up.invoice_number)
        if known is None:
            continue
        found.append(
            WriteOffLag(
                invoice=given_up.invoice_number,
                customer=known[0],
                issued_on=known[1],
                given_up_on=day_of(given_up.written_off_at, offset_hours=offset),
                amount=given_up.amount,
            )
        )
    return sorted(found, key=lambda row: (-row.days, row.invoice))


def by_customer(tx: Transaction) -> list[CustomerWriteOff]:
    """The same write-offs per customer, the longest average first."""
    running: dict[str, list[int]] = {}
    for entry in write_offs(tx):
        row = running.setdefault(entry.customer, [0, 0, 0, 0])
        row[0] += 1
        row[1] += entry.days
        row[2] = max(row[2], entry.days)
        row[3] += entry.amount.cents
    found = [
        CustomerWriteOff(
            customer=customer,
            write_offs=counts[0],
            days=counts[1] // counts[0],
            worst_days=counts[2],
            amount=Money(counts[3]),
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.days, row.customer))
