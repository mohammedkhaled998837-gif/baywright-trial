"""Version 18: a reminder was sent, and when.

Chasing a debt is a series of small events - a letter, a call, a second letter - and a
business that cannot say when it last asked for its money either asks too often or not at
all. The reminder is its own dated row with a note, beside the invoice rather than on it:
the invoice is issued once and never edited, and a reminder is something that happened
afterwards.

Keeping them lets the next person see the whole chase: what was asked for, when, and what
was said.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS

INVOICE_REMINDER = f"""
CREATE TABLE invoice_reminder (
    {IDENTIFIER},
    invoice_id TEXT NOT NULL REFERENCES invoice(id),
    sent_at TEXT NOT NULL,
    note TEXT,
    {STAMPS}
)
"""

REMINDER_INDEXES = (
    "CREATE INDEX invoice_reminder_invoice ON invoice_reminder (invoice_id, sent_at)",
)

INVOICE_REMINDER_SCHEMA = Migration(
    version=18,
    name="invoice_reminder",
    statements=(INVOICE_REMINDER, *REMINDER_INDEXES),
)
