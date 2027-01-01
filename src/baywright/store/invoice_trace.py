"""
Every payment and credit against one bill.

A bill's balance is the sum of three things that are written in three places: what it
charged, what was paid against it and what was taken off it. The statement page puts them in
one running balance for a customer; nothing does it for one bill, which is where the
questions arrive: why is this bill still open, and what is the customer arguing about.

Every payment and credit against one bill is listed oldest first with the amount and the
reference, and the closing balance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import balance as balances
from baywright.store import invoicing, support

MAX_ROWS: Final[int] = 500


@dataclass(frozen=True, slots=True)
class BillEntry:
    """One entry against one bill: what it was, when, how much and any reference."""

    at: str
    kind: str
    amount: Money
    reference: str


@dataclass(frozen=True, slots=True)
class BillTrace:
    """One bill's history: what it charged, the entries against it and the balance left."""

    number: str
    total: Money
    entries: tuple[BillEntry, ...]
    balance: Money


def trace(tx: Transaction, *, number: str) -> BillTrace:
    """Every payment and credit against one bill, oldest first, with the balance left."""
    support.check_page_size(MAX_ROWS)
    invoice = invoicing.require_by_number(tx, number)
    statement = (
        "SELECT paid_at AS at, 'payment' AS kind, amount_cents AS cents, "
        "COALESCE(reference, '') AS reference FROM invoice_payment WHERE invoice_id = ? "
        "UNION ALL "
        "SELECT credited_at AS at, 'credit' AS kind, -amount_cents AS cents, reason AS reference "
        "FROM invoice_credit WHERE invoice_id = ? "
        "UNION ALL SELECT occurred_at,kind,cents,reason FROM action_entry WHERE invoice_id=? "
        "ORDER BY at"
    )
    entries = tuple(
        BillEntry(
            at=str(row["at"]),
            kind=str(row["kind"]),
            amount=Money(int(row["cents"])),
            reference=str(row["reference"]),
        )
        for row in tx.query_all(statement, (invoice.id, invoice.id, invoice.id))
    )
    balance = balances.outstanding_of(tx, invoice.id)
    return BillTrace(number=invoice.number, total=invoice.total, entries=entries, balance=balance)
