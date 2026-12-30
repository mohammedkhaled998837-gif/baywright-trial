"""Version 9: the invoice a customer is sent.

Storage and handling are priced separately and each keeps its own ledger of
charges. An invoice is the document that puts them on one page for one period:
a numbered header with the total, and one line per charge it includes, so every
pound on the bill can be traced back to a stored charge.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS

INVOICE = f"""
CREATE TABLE invoice (
    {IDENTIFIER},
    number TEXT NOT NULL UNIQUE,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    currency TEXT NOT NULL,
    total_cents INTEGER NOT NULL,
    issued_at TEXT NOT NULL,
    {STAMPS},
    UNIQUE (period_start, period_end),
    CHECK (total_cents >= 0)
)
"""

INVOICE_LINE = f"""
CREATE TABLE invoice_line (
    {IDENTIFIER},
    invoice_id TEXT NOT NULL REFERENCES invoice(id),
    source TEXT NOT NULL CHECK (source IN ('storage', 'handling')),
    source_id TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    {STAMPS},
    UNIQUE (invoice_id, source, source_id),
    CHECK (amount_cents >= 0)
)
"""

INVOICING_INDEXES = (
    "CREATE INDEX invoice_period ON invoice (period_start, period_end)",
    "CREATE INDEX invoice_line_invoice ON invoice_line (invoice_id, source)",
)

INVOICING_SCHEMA = Migration(
    version=9,
    name="invoicing",
    statements=(INVOICE, INVOICE_LINE, *INVOICING_INDEXES),
)
