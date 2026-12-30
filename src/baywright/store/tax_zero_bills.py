"""Bills that went out charged at no tax at all, with the money they carried.

A tax rate of zero is a real rate: exports, exempt goods and a handful of customers carry it, and a
book that charges it needs the list of who it was charged to. The same list is also how a wrong
setting is found, because a bill that should have carried tax and did not is invisible in a tax
total and obvious in a list of the bills that carried none.

Only live bills are listed. A voided bill charged at no tax has been unsaid, and a disputed one is
already being argued about somewhere else.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class ZeroTaxBill:
    """One live bill charged at no tax: who it went to and what it came to."""

    customer: str
    number: str
    period: str
    total: Money


def bills(tx: Transaction) -> list[ZeroTaxBill]:
    """Every live bill charged at no tax, the one that carried most money first."""
    found: list[ZeroTaxBill] = []
    for invoice in invoicing.list_invoices(tx, limit=MAX_ROWS):
        if invoice.voided_at is not None or invoice.tax_basis_points != 0:
            continue
        found.append(
            ZeroTaxBill(
                customer=invoice.customer_code or invoice.customer_id or "unknown",
                number=invoice.number,
                period=f"{invoice.period_start.isoformat()}..{invoice.period_end.isoformat()}",
                total=invoice.total,
            )
        )
    return sorted(found, key=lambda bill: (-bill.total.cents, bill.number))


def money(tx: Transaction) -> Money:
    """What all the bills charged at no tax came to together."""
    return Money(sum(bill.total.cents for bill in bills(tx)))
