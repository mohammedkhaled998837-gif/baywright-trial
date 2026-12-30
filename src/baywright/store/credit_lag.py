"""How long after a bill went out the warehouse had to correct it.

A credit note is the warehouse admitting a bill was wrong, and the days between the bill and the
note are the days the customer spent believing a wrong number. Both days are on the record - the
day the bill was issued and the day the credit was written - and nothing subtracts them, so the
cost of getting a bill right the first time is invisible.

A credit against a bill that is not live is left out: a bill voided for naming the wrong
customer is a different failure, and folding it into this one would make the correction lag look
worse than it is. The average is per customer as well as overall, because a customer whose
credits always land a month later is being corrected late every time, not unlucky once.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import credit_notes, invoicing, warehouse

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class CreditLag:
    """One credit note, and the days between the bill it corrects and the correction."""

    invoice: str
    customer: str
    issued_on: date
    credited_on: date
    amount: Money

    @property
    def days(self) -> int:
        """How many whole days the correction took, counted from the day of issue."""
        return max(0, (self.credited_on - self.issued_on).days)


@dataclass(frozen=True, slots=True)
class CustomerLag:
    """One customer's corrections added up: how many, how slow, and how much."""

    customer: str
    credits: int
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


def corrections(tx: Transaction) -> list[CreditLag]:
    """Every correction to a live bill, the slowest first."""
    offset = warehouse.offset_hours(tx)
    bills = _bills(tx)
    found: list[CreditLag] = []
    for credit in credit_notes.credit_notes(tx, limit=MAX_ROWS):
        known = bills.get(credit.invoice_number)
        if known is None:
            continue
        found.append(
            CreditLag(
                invoice=credit.invoice_number,
                customer=known[0],
                issued_on=known[1],
                credited_on=day_of(credit.credited_at, offset_hours=offset),
                amount=credit.amount,
            )
        )
    return sorted(found, key=lambda row: (-row.days, row.invoice))


def by_customer(tx: Transaction) -> list[CustomerLag]:
    """The same corrections per customer, the slowest average first."""
    running: dict[str, list[int]] = {}
    for credit in corrections(tx):
        row = running.setdefault(credit.customer, [0, 0, 0, 0])
        row[0] += 1
        row[1] += credit.days
        row[2] = max(row[2], credit.days)
        row[3] += credit.amount.cents
    found = [
        CustomerLag(
            customer=customer,
            credits=counts[0],
            days=counts[1] // counts[0],
            worst_days=counts[2],
            amount=Money(counts[3]),
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.days, row.customer))
