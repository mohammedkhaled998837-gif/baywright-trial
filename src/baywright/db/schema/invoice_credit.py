"""Version 13: what a customer was credited against an invoice.

A credit note is the other way an invoice's open balance changes. A payment is
money arriving; a credit is a charge being taken back - a rate that was wrong, a
service that was not delivered, a goodwill adjustment - and the two are kept apart
because a customer's question about "what did I pay" and "what did you take off"
has two different answers. Like a payment, a credit is its own dated row with a
reason, so the invoice itself is still issued once and never edited, and the open
balance is computed from all three: the total, what was paid, what was credited.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS

INVOICE_CREDIT = f"""
CREATE TABLE invoice_credit (
    {IDENTIFIER},
    invoice_id TEXT NOT NULL REFERENCES invoice(id),
    amount_cents INTEGER NOT NULL,
    currency TEXT NOT NULL,
    reason TEXT NOT NULL,
    credited_at TEXT NOT NULL,
    {STAMPS},
    CHECK (amount_cents > 0),
    CHECK (length(trim(reason)) > 0)
)
"""

CREDIT_INDEXES = (
    "CREATE INDEX invoice_credit_invoice ON invoice_credit (invoice_id, credited_at)",
)

INVOICE_CREDIT_SCHEMA = Migration(
    version=13,
    name="invoice_credit",
    statements=(INVOICE_CREDIT, *CREDIT_INDEXES),
)
