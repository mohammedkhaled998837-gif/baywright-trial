"""Version 22: money added to a bill after it was issued.

An invoice is issued once and never edited, so a charge that arrives later - a late fee,
a re-delivery, a handling charge the customer agreed to - cannot be a line on it. It is
its own row beside the invoice, dated, with the reason kept: a bill that grows after it
was sent has to be able to say why, and the person answering the phone needs the answer.

Fees add to what is owed, which is why they are subtracted from the balance in the same
place payments and credits are: one rule for "what is open", never a second one.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

FEE_SCHEMA = Migration(
    version=22,
    name="invoice_fee",
    statements=(
        """
        CREATE TABLE IF NOT EXISTS invoice_fee (
            id TEXT PRIMARY KEY,
            invoice_id TEXT NOT NULL REFERENCES invoice(id),
            amount_cents INTEGER NOT NULL,
            currency TEXT NOT NULL,
            reason TEXT NOT NULL,
            charged_on TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """,
        "CREATE INDEX invoice_fee_invoice ON invoice_fee (invoice_id)",
    ),
)
