"""What an invoice still owes: the one place that number is computed.

An invoice is issued once and never edited. Three things move its open balance, and
they are kept apart because each answers a different question: the total says what
was billed, a payment says what arrived, a credit says what was taken back. The
balance is the first minus the other two, and it is computed here rather than in
each caller, because two places computing "what is open" is two places that can
disagree - and the one a customer is quoted has to be the one a payment is refused
against.

The sums are asked of the database, not of a list of rows a caller happened to read:
a payment recorded after that read would otherwise not count.
"""

from __future__ import annotations

import sqlite3

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import invoicing


def paid_of(tx: Transaction, invoice_id: str) -> Money:
    """The money received against one invoice, which is zero when none has."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM invoice_payment WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


def credited_of(tx: Transaction, invoice_id: str) -> Money:
    """What has been taken off one invoice, which is zero when nothing has."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM invoice_credit WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


def written_off_of(tx: Transaction, invoice_id: str) -> Money:
    """What has been given up on for one invoice, which is zero when nothing has."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM invoice_writeoff WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


def fees_of(tx: Transaction, invoice_id: str) -> Money:
    """What has been added to one invoice after it was issued, which is zero when nothing."""
    row: sqlite3.Row | None = tx.query_one(
        "SELECT COALESCE(SUM(amount_cents), 0) AS total FROM invoice_fee WHERE invoice_id = ?",
        (invoice_id,),
    )
    return Money(0 if row is None else int(row["total"]))


def outstanding_of(tx: Transaction, invoice_id: str) -> Money:
    """What is still owed: the total plus fees, less everything taken off it."""
    invoice = invoicing.require(tx, invoice_id)
    if invoice.voided_at is not None:
        # A void invoice was issued in error: it owes nothing, whatever is on it.
        return Money(0)
    taken = (
        paid_of(tx, invoice_id).cents
        + credited_of(tx, invoice_id).cents
        + written_off_of(tx, invoice_id).cents
    )
    return Money(invoice.total.cents + fees_of(tx, invoice_id).cents - taken)
