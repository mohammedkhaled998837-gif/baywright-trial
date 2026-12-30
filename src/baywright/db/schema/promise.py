"""Version 21: the day a customer said the money would arrive.

A reminder records that the business asked; a promise records what the customer answered.
Keeping the date as its own row - rather than a column on the invoice - means a customer
who moves the date twice leaves a trail, and the invoice itself stays exactly as issued.

Whether a promise was kept is not stored. It is worked out from the payments when the
report runs, because a stored verdict would go stale the moment money arrived late.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

PROMISE_SCHEMA = Migration(
    version=21,
    name="invoice_promise",
    statements=(
        """
        CREATE TABLE IF NOT EXISTS invoice_promise (
            id TEXT PRIMARY KEY,
            invoice_id TEXT NOT NULL REFERENCES invoice(id),
            promised_on TEXT NOT NULL,
            noted_at TEXT NOT NULL,
            note TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """,
        "CREATE INDEX invoice_promise_invoice ON invoice_promise (invoice_id)",
        "CREATE INDEX invoice_promise_day ON invoice_promise (promised_on)",
    ),
)
