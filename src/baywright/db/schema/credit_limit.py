"""Version 20: how much a customer is allowed to owe at once.

Terms say when a bill is due; a credit limit says how much of the book one customer may
hold in the first place. The two are different controls: a customer on thirty-day terms
who never pays still passes every lateness check for a month, and the only way to notice
the exposure growing is to have written the limit down before it was reached.

The limit is nullable, because most partners never agreed one, and a report that treated
a missing limit as zero would show every existing customer as over it.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

CREDIT_LIMIT_COLUMNS = ("ALTER TABLE partner ADD COLUMN credit_limit_cents INTEGER",)

CREDIT_LIMIT_SCHEMA = Migration(
    version=20,
    name="credit_limit",
    statements=CREDIT_LIMIT_COLUMNS,
)
