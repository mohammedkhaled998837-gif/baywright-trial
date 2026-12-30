"""Version 19: how long a customer has to pay, and when each bill falls due.

An invoice's age and its due date are different questions. A bill on thirty-day terms is
not late the day after it was issued, and a report that counts every day since the issue
date as a day of delay is a report that sends reminders to customers who are inside their
terms.

So the terms live on the partner - they are a property of the customer, not of one bill -
and the due date is written on the invoice when it is issued. Both are nullable: an
existing partner has no terms recorded and an existing invoice has no due date, and
inventing either would put a claim on the books that nobody agreed to.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

TERMS_COLUMNS = (
    "ALTER TABLE partner ADD COLUMN payment_terms_days INTEGER",
    "ALTER TABLE invoice ADD COLUMN due_on TEXT",
    "CREATE INDEX invoice_due ON invoice (due_on)",
)

PAYMENT_TERMS_SCHEMA = Migration(
    version=19,
    name="payment_terms",
    statements=TERMS_COLUMNS,
)
