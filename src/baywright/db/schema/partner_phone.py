"""
Version 28: the number to ring a partner on.

Every partner has an email address in this system and no telephone number, which is the
wrong way round for the call that actually settles a short delivery: somebody rings the
gate. The number goes on the partner as one nullable column, written by hand because nothing
imports it.

Nullable on purpose. A partner without a number is not a partner with an empty number; it is
one nobody has recorded a way to ring, and the pages that read this column say which is
which.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

PARTNER_PHONE_SCHEMA = Migration(
    version=28,
    name="partner_phone",
    statements=("ALTER TABLE partner ADD COLUMN phone TEXT",),
)
