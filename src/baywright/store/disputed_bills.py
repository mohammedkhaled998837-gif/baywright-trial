"""
The bills being argued about, one row each, oldest argument first.

A dispute page counts the money and the reasons; it does not hand anybody the list to work
through. The list is what a credit controller actually needs: which bill, which customer, how
much and why, with the reason as it was recorded rather than grouped into a category. The bills
carry all of it, so the list is a read of rows already on the record and nothing has to be typed
twice.

A voided bill is not on the list: the argument was settled by unsaying the bill, and leaving it
on a work list would have somebody chase a bill that no longer exists. The oldest argument comes
first because it is the one that has been blocking the most money for the longest.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500
NO_REASON: Final[str] = "no reason given"


@dataclass(frozen=True, slots=True)
class DisputedBill:
    """One bill being argued about: who owes it, what it comes to, and why it is argued."""

    customer: str
    number: str
    reason: str
    total: Money
    period: str


def bills(tx: Transaction) -> list[DisputedBill]:
    """Every live bill being argued about, the one that has held money longest first."""
    found: list[DisputedBill] = []
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None or invoice.disputed_at is None:
            continue
        found.append(
            DisputedBill(
                customer=invoice.customer_code or invoice.customer_id or "unknown",
                number=invoice.number,
                reason=(invoice.dispute_reason or "").strip() or NO_REASON,
                total=invoice.total,
                period=f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
            )
        )
    return sorted(found, key=lambda bill: (bill.period, bill.number))


def money(tx: Transaction) -> Money:
    """What all the bills being argued about come to together."""
    return Money(sum(bill.total.cents for bill in bills(tx)))
