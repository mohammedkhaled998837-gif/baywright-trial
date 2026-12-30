"""
The live bills charged at one tax rate, with the money they carried.

A rate page says how much tax each rate produced; it does not hand anybody the bills behind one
rate. That list is what an accountant asks for: every bill at fourteen percent, with the
customer and the money, so the figure can be checked against the return rather than trusted. The
bills carry the rate and the money, so the list is a filtered read of rows already on the
record.

A voided bill is never on the list, because it was billed and unsaid and is not part of any
return.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class RatedBill:
    """One bill charged at one rate: who it went to, its period, and what it came to."""

    customer: str
    number: str
    period: str
    subtotal: Money
    tax: Money


def at_rate(tx: Transaction, *, basis_points: int) -> list[RatedBill]:
    """Every live bill charged at one rate, the one that carried most money first."""
    found = [
        RatedBill(
            customer=invoice.customer_code or invoice.customer_id or "unknown",
            number=invoice.number,
            period=f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
            subtotal=invoice.subtotal,
            tax=invoice.tax,
        )
        for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS)
        if invoice.voided_at is None and invoice.tax_basis_points == basis_points
    ]
    return sorted(found, key=lambda bill: (-bill.subtotal.cents, bill.number))


def tax_at_rate(tx: Transaction, *, basis_points: int) -> Money:
    """What the bills at one rate produced in tax together."""
    return Money(sum(bill.tax.cents for bill in at_rate(tx, basis_points=basis_points)))
