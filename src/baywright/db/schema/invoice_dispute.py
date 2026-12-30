"""Version 17: an invoice the customer is arguing about.

A dispute is not a credit and not a write-off: nothing has been taken off and nothing has
been given up on - the customer says the bill is wrong and the argument is open. The
balance stays exactly where it was, because the money is still owed until somebody
agrees otherwise, but the debt is no longer something to chase in the same way, and a
report that cannot tell a disputed invoice from a quiet one is a report that sends
reminder letters to customers who are already on the phone.

Two nullable columns, so every invoice already issued is not disputed and needs no
backfill; resolving clears them and leaves the audit trail to say who did what.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

DISPUTE_COLUMNS = (
    "ALTER TABLE invoice ADD COLUMN disputed_at TEXT",
    "ALTER TABLE invoice ADD COLUMN dispute_reason TEXT",
)

INVOICE_DISPUTE_SCHEMA = Migration(
    version=17,
    name="invoice_dispute",
    statements=DISPUTE_COLUMNS,
)
