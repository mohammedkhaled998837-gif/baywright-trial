"""How long the money has been owed: the age of the book, weighted by what is owed.

An aging report bands the bills; a single number is what a board asks for and what a trend is drawn
from. The number that means something is the money-weighted age - a thousand pounds open for a year
and one pound open for a day is not a book that averages six months - and it is arithmetic over the
days each open bill has been open and the money still on it.

A bill with nothing left on it is not open and is left out. A voided bill was never owed. The
weight is the outstanding money rather than the bill's total, because the part already paid is not
still owed and its age is not the age of what remains.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from baywright.clock import day_of, from_text
from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance, invoicing, partners, warehouse
from baywright.store.history import historical


@dataclass(frozen=True, slots=True)
class BookAge:
    """The open book at one moment: what is owed and how long it has been owed."""

    bills: int
    owed: Money
    days: int
    worst_days: int


@historical
def age(tx: Transaction, *, as_of: date, customer: str | None = None) -> BookAge:
    """The money-weighted age of the open book as of a day.

    ``customer`` reads one account's book, which is the question a collector asks: how old is the
    money this one customer owes, not how old the whole ledger is.
    """
    code = None if customer is None else partners.require_by_code(tx, customer).code
    offset = warehouse.offset_hours(tx)
    bills = 0
    owed_cents = 0
    weighted = 0
    positive = 0
    worst = 0
    for invoice in invoicing.list_invoices(tx):
        if invoice.voided_at is not None:
            continue
        if code is not None and invoice.customer_code != code:
            continue
        cents = balance.outstanding_of(tx, invoice.id).cents
        owed_cents += cents
        if cents <= 0:
            continue
        days = max(0, (as_of - day_of(from_text(invoice.issued_at), offset_hours=offset)).days)
        bills += 1
        positive += cents
        weighted += cents * days
        worst = max(worst, days)
    return BookAge(
        bills=bills,
        owed=Money(owed_cents),
        days=0 if positive == 0 else round(weighted / positive),
        worst_days=worst,
    )
