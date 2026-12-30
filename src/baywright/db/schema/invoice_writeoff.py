"""Version 14: what was given up on, and why.

An invoice that will never be paid is not a credit: a credit is a charge taken off
because it was wrong, and a write-off is money that was owed and will not arrive. The
two belong in different places because they say different things about a business -
one is a correction, the other is a loss - and a report that mixed them would hide
the loss inside the corrections.

So a write-off is its own row with its own reason and its own day, the invoice is
still issued once and never edited, and the open balance is the total less payments,
less credits, less write-offs.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS

INVOICE_WRITEOFF = f"""
CREATE TABLE invoice_writeoff (
    {IDENTIFIER},
    invoice_id TEXT NOT NULL REFERENCES invoice(id),
    amount_cents INTEGER NOT NULL,
    currency TEXT NOT NULL,
    reason TEXT NOT NULL,
    written_off_at TEXT NOT NULL,
    {STAMPS},
    CHECK (amount_cents > 0),
    CHECK (length(trim(reason)) > 0)
)
"""

WRITEOFF_INDEXES = (
    "CREATE INDEX invoice_writeoff_invoice ON invoice_writeoff (invoice_id, written_off_at)",
)

INVOICE_WRITEOFF_SCHEMA = Migration(
    version=14,
    name="invoice_writeoff",
    statements=(INVOICE_WRITEOFF, *WRITEOFF_INDEXES),
)
