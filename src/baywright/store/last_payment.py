"""When each customer last paid anything, and what is still owed since.

An aging report measures the bills; a customer's silence is a different signal. A customer who paid
something last week is engaged even if an old bill is open, and one who has paid nothing for four
months is a relationship that has stopped - and the money owed by the second is money the warehouse
should be chasing differently from the first.

The page reads the last payment against the open balance, so the two questions are answered on one
line: how long since anything came in, and what is still owed. A customer who owes nothing is left
out, because there is nothing to chase and the page is about money owed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance, invoicing, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class CustomerSilence:
    """One customer, the last payment that came in, and what is owed since."""

    customer: str
    last_paid: date | None
    days: int | None
    open: Money


@historical
def by_customer(tx: Transaction, *, as_of: date) -> list[CustomerSilence]:
    """Every customer owing money, the one silent longest first."""
    paid: dict[str, date] = {}
    rows = tx.query_all(
        "SELECT COALESCE(partner.code, '') AS customer, MAX(payment.paid_at) AS last_paid "
        "FROM active_payment payment "
        "JOIN invoice bill ON bill.id = payment.invoice_id "
        "LEFT JOIN partner ON partner.id = bill.customer_id "
        "GROUP BY customer"
    )
    for row in rows:
        paid[str(row["customer"])] = day_of(
            from_text(str(row["last_paid"])), offset_hours=warehouse.offset_hours(tx)
        )
    owed: dict[str, int] = {}
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        cents = balance.outstanding_of(tx, invoice.id).cents
        code = invoice.customer_code or ""
        owed[code] = owed.get(code, 0) + cents
    found = [
        CustomerSilence(
            customer=customer,
            last_paid=paid.get(customer),
            days=None if customer not in paid else max(0, (as_of - paid[customer]).days),
            open=Money(cents),
        )
        for customer, cents in owed.items()
        if cents > 0
    ]
    return sorted(
        found,
        key=lambda row: (
            row.days is not None,
            -(row.days or 0),
            -row.open.cents,
            row.customer,
        ),
    )
