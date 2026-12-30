"""Version 12: what a customer has paid against an invoice.

An invoice is a claim; a payment is the money that answers it. Keeping them apart
is what makes a balance possible: the invoice never changes once issued, and every
payment is its own dated row, so a customer asking "what is still open" gets an
answer computed from the two, and a dispute can be traced to the payment it is
about rather than to an edited total.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS

INVOICE_PAYMENT = f"""
CREATE TABLE invoice_payment (
    {IDENTIFIER},
    invoice_id TEXT NOT NULL REFERENCES invoice(id),
    amount_cents INTEGER NOT NULL,
    currency TEXT NOT NULL,
    reference TEXT,
    paid_at TEXT NOT NULL,
    {STAMPS},
    CHECK (amount_cents > 0)
)
"""

PAYMENT_INDEXES = ("CREATE INDEX invoice_payment_invoice ON invoice_payment (invoice_id, paid_at)",)

INVOICE_PAYMENT_SCHEMA = Migration(
    version=12,
    name="invoice_payment",
    statements=(INVOICE_PAYMENT, *PAYMENT_INDEXES),
)
