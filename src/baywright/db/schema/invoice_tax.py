"""Version 11: what an invoice was charged before tax, and the tax itself.

A bill is not only the sum of its charges: a customer is charged tax on that sum,
and the rate is a fact about the invoice that has to survive on the row. Storing
the subtotal and the tax separately, rather than only the total, keeps the
arithmetic checkable years later - the tax can be recomputed from the two figures
that are on the bill, and a change in the tax rate cannot silently rewrite a bill
that was already issued.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

ADD_SUBTOTAL = "ALTER TABLE invoice ADD COLUMN subtotal_cents INTEGER NOT NULL DEFAULT 0"
FILL_SUBTOTAL = "UPDATE invoice SET subtotal_cents = total_cents"
ADD_TAX_POINTS = "ALTER TABLE invoice ADD COLUMN tax_basis_points INTEGER NOT NULL DEFAULT 0"
ADD_TAX = "ALTER TABLE invoice ADD COLUMN tax_cents INTEGER NOT NULL DEFAULT 0"

INVOICE_TAX_SCHEMA = Migration(
    version=11,
    name="invoice_tax",
    statements=(ADD_SUBTOTAL, FILL_SUBTOTAL, ADD_TAX_POINTS, ADD_TAX),
)
