"""What each customer owes, one line per customer.

The aging report answers "how late is the money"; this answers "who owes it". They read
the same balance, from the same place, so a customer's line here and the invoices behind
it can never disagree - which is the only reason a summary like this is worth having.

A customer with nothing open is still listed when something was invoiced to them: a
customer who has paid in full is a fact worth seeing, and a list that only shows debtors
makes it impossible to tell "paid" from "never billed". The line says both: what was
invoiced and what is left.
"""

from __future__ import annotations

from dataclasses import dataclass

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance, invoicing


# One page of invoices is what a summary reads; the store refuses a larger page, and a
# warehouse with more than this many bills wants a date range rather than a list.
@dataclass(frozen=True, slots=True)
class CustomerBalance:
    """One customer's account in one line."""

    customer: str
    invoices: int
    currency: str
    invoiced: Money
    paid: Money
    credited: Money
    written_off: Money
    open: Money
    held_money: Money = Money(0)
    adjustments: Money = Money(0)


def by_customer(tx: Transaction) -> list[CustomerBalance]:
    """Every customer with an invoice, the ones who owe the most first."""
    running: dict[str, balance.Totals] = {}
    currency = ""
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        code = invoice.customer_code or ""
        running.setdefault(code, balance.Totals()).add(balance.amounts(tx, invoice))
        currency = currency or invoice.currency
    found = [
        CustomerBalance(
            customer=code,
            invoices=counts.invoices,
            currency=currency,
            invoiced=counts.invoiced,
            paid=counts.paid,
            credited=counts.credited,
            written_off=counts.written_off,
            adjustments=counts.adjustments,
            open=counts.open,
            held_money=counts.held_money,
        )
        for code, counts in running.items()
    ]
    return sorted(found, key=lambda entry: (-entry.open.cents, entry.customer))
