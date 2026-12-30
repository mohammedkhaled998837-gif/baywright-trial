"""Version 16: who an invoice is addressed to.

An invoice without a customer is a number with a total: it cannot be sent, it cannot
be argued about, and the only question it answers is "how much did we bill". Naming the
customer turns the same rows into a statement - what this customer was billed, what
they paid, what they still owe - which is the question a warehouse operator is actually
asked.

The column is nullable because the invoices already issued have no customer recorded
and inventing one would be a lie in the ledger. New invoices require it: the command
refuses to issue a bill with no customer, so the column fills as bills are issued and
nothing existing has to be guessed.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

CUSTOMER_COLUMN = (
    "ALTER TABLE invoice ADD COLUMN customer_id TEXT REFERENCES partner(id)",
    "CREATE INDEX invoice_customer ON invoice (customer_id, issued_at)",
)

INVOICE_CUSTOMER_SCHEMA = Migration(
    version=16,
    name="invoice_customer",
    statements=CUSTOMER_COLUMN,
)
