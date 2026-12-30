"""
The terms each customer was given, against the terms their bills were actually issued on.

A partner record holds the days somebody agreed, and every bill holds the day it falls due.
Where the two disagree the customer is being chased on terms nobody agreed to, or being given
longer than the record says, and neither is visible in a page that reads only one of them. Both
are on the record.

The difference is the bill's due day less the period end, minus the agreed days: a positive
number means the customer got longer than the record says, a negative one means they were chased
early. A customer with no agreed terms or no dated bill is not a difference and is left out.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Final

from baywright.db.connection import Transaction
from baywright.store import invoicing, partners

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class TermsGap:
    """One customer: the days agreed, the days their bills allowed, and the difference."""

    customer: str
    agreed: int
    allowed: int

    @property
    def gap(self) -> int:
        """How many days longer than agreed the bills allowed."""
        return self.allowed - self.agreed


def by_customer(tx: Transaction) -> list[TermsGap]:
    """Each customer whose bills disagree with their terms, the widest gap first."""
    agreed = {
        partner.code: partner.payment_terms_days
        for partner in partners.list_partners(tx, limit=MAX_ROWS)
        if partner.payment_terms_days is not None
    }
    allowed: dict[str, int] = {}
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None or invoice.due_on is None:
            continue
        customer = invoice.customer_code or ""
        if customer not in agreed:
            continue
        days = (date.fromisoformat(invoice.due_on) - invoice.period_end).days
        allowed[customer] = max(allowed.get(customer, days), days)
    found = [
        TermsGap(customer=customer, agreed=int(agreed[customer]), allowed=days)
        for customer, days in allowed.items()
        if agreed[customer] is not None and days != int(agreed[customer])
    ]
    return sorted(found, key=lambda row: (-abs(row.gap), row.customer))
