"""Bills past the day they were due: the debts that are actually late.

Age is not lateness. A bill on thirty-day terms is a week old and not late at all, and a
report that counts days since the issue date as days of delay sends reminders to customers
who are inside their terms - which is both rude and a good way to lose the argument when
the customer is right.

So lateness is measured from the due date the invoice was issued with. A bill with no due
date is not counted: nobody agreed a date, so nobody is late, and inventing one here would
be inventing the claim too.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.db.connection import Transaction
from baywright.errors import ConflictError
from baywright.money import Money
from baywright.store import balance, invoicing
from baywright.store.history import historical

# One page of invoices is what this reads; a bigger book wants a window.


@dataclass(frozen=True, slots=True)
class OverdueInvoice:
    """One bill past its due date, and how far past it is."""

    number: str
    customer: str
    currency: str
    due_on: date
    days_overdue: int
    open: Money
    disputed: bool


@historical
def overdue(tx: Transaction, *, as_of: date) -> list[OverdueInvoice]:
    """Every open bill whose due date has passed, the latest one first."""
    found: list[OverdueInvoice] = []
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None or invoice.due_on is None:
            continue
        owed = balance.outstanding_of(tx, invoice.id)
        if owed.cents <= 0:
            continue
        due_on = date.fromisoformat(invoice.due_on)
        days = (as_of - due_on).days
        if days <= 0:
            continue
        found.append(
            OverdueInvoice(
                number=invoice.number,
                customer=invoice.customer_code or "",
                currency=invoice.currency,
                due_on=due_on,
                days_overdue=days,
                open=owed,
                disputed=invoice.disputed_at is not None,
            )
        )
    return sorted(found, key=lambda entry: (-entry.days_overdue, entry.number))


@historical
def write_off_candidates(
    tx: Transaction, *, as_of: date, older_than_days: int = 90
) -> list[OverdueInvoice]:
    """Late bills old enough that somebody should decide to chase them or give up.

    A bill nobody has paid anything against and that is this far past its date is the one a
    business either pursues deliberately or writes off; leaving it on the books forever
    makes the ageing look better than the money is. Only bills with no payment at all are
    offered: a customer paying something is still paying.
    """
    if older_than_days < 1:
        raise ConflictError("the age has to be at least a day", older_than_days=older_than_days)
    candidates: list[OverdueInvoice] = []
    for entry in overdue(tx, as_of=as_of):
        if entry.days_overdue < older_than_days:
            continue
        if (
            tx.query_one(
                "SELECT 1 FROM active_payment p JOIN invoice i ON i.id = p.invoice_id "
                "WHERE i.number = ? LIMIT 1",
                (entry.number,),
            )
            is not None
        ):
            continue
        candidates.append(entry)
    return candidates
