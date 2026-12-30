"""Version 15: an invoice issued in error can be marked void, never edited.

An invoice is issued once and never edited - that is what makes the number on it mean
something. But an invoice can be wrong in a way a credit cannot fix: a period billed
twice, a customer billed under the wrong number, a run repeated after a mistake. The
answer is not to change the invoice, because the customer may already have a copy; it
is to mark it void, with the day and the reason, so it stays readable and stops
counting.

The two columns are nullable, so every invoice that already exists is not void and
needs no backfill.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

VOID_COLUMNS = (
    "ALTER TABLE invoice ADD COLUMN voided_at TEXT",
    "ALTER TABLE invoice ADD COLUMN void_reason TEXT",
)

INVOICE_VOID_SCHEMA = Migration(
    version=15,
    name="invoice_void",
    statements=VOID_COLUMNS,
)
