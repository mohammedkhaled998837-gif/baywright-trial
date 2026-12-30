"""How long after a bill went out the extra charge was discovered.

A fee added after issue is work the bill missed, and the days between the bill and the fee are
the days the warehouse was paying for something it had not charged for. Both days are on the
record - the day the bill was issued and the day the fee was charged - and nothing subtracts
them, so a rate card that is missing a line looks the same as a rate card that is right.

A fee on a bill that is no longer live is left out, for the same reason the money is: a bill
voided for naming the wrong customer never asked anybody for anything, so the fee on it was
never a correction of a real bill. The average is per customer as well, because a customer whose
fees always arrive a month later is a customer whose work the rate card does not describe.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.clock import from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import fees, invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class FeeLag:
    """One fee, and the days between the bill it belongs to and the charge being added."""

    invoice: str
    customer: str
    issued_on: date
    charged_on: date
    amount: Money

    @property
    def days(self) -> int:
        """How many whole days the charge took to be discovered, from the day of issue."""
        return max(0, (self.charged_on - self.issued_on).days)


@dataclass(frozen=True, slots=True)
class CustomerFeeLag:
    """One customer's fees added up: how many, how late, and how much."""

    customer: str
    fees: int
    days: int
    worst_days: int
    amount: Money


def _bills(tx: Transaction) -> dict[str, tuple[str, date]]:
    """Each live bill's number, its customer and the day it was issued."""
    return {
        invoice.number: (invoice.customer_code or "", from_text(invoice.issued_at).date())
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None
    }


def charges(tx: Transaction) -> list[FeeLag]:
    """Every fee on a live bill, the one discovered latest first."""
    bills = _bills(tx)
    found: list[FeeLag] = []
    for fee in fees.fees(tx, limit=MAX_ROWS):
        known = bills.get(fee.invoice_number)
        if known is None:
            continue
        found.append(
            FeeLag(
                invoice=fee.invoice_number,
                customer=known[0],
                issued_on=known[1],
                charged_on=fee.charged_on,
                amount=fee.amount,
            )
        )
    return sorted(found, key=lambda row: (-row.days, row.invoice))


def by_customer(tx: Transaction) -> list[CustomerFeeLag]:
    """The same fees per customer, the latest average first."""
    running: dict[str, list[int]] = {}
    for fee in charges(tx):
        row = running.setdefault(fee.customer, [0, 0, 0, 0])
        row[0] += 1
        row[1] += fee.days
        row[2] = max(row[2], fee.days)
        row[3] += fee.amount.cents
    found = [
        CustomerFeeLag(
            customer=customer,
            fees=counts[0],
            days=counts[1] // counts[0],
            worst_days=counts[2],
            amount=Money(counts[3]),
        )
        for customer, counts in running.items()
    ]
    return sorted(found, key=lambda row: (-row.days, row.customer))
