"""Version 8: charging for the handling a document causes.

Storage is billed for the time stock sits still; handling is billed for the work
of moving it: a unit received and a unit shipped. The tariff is dated the same way
the storage tariff is, and a charge names the document it came from, so a bill can
always be traced back to the receipt or the shipment that caused it.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS, STATUS

HANDLING_RATE = f"""
CREATE TABLE handling_rate (
    {IDENTIFIER},
    document_kind TEXT NOT NULL CHECK (document_kind IN ('receipt', 'shipment')),
    cents_per_unit INTEGER NOT NULL,
    currency TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    {STATUS},
    {STAMPS},
    UNIQUE (document_kind, effective_from),
    CHECK (cents_per_unit >= 0)
)
"""

HANDLING_CHARGE = f"""
CREATE TABLE handling_charge (
    {IDENTIFIER},
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    document_kind TEXT NOT NULL CHECK (document_kind IN ('receipt', 'shipment')),
    reference_id TEXT NOT NULL,
    quantity_milli INTEGER NOT NULL,
    cents_per_unit INTEGER NOT NULL,
    currency TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    {STAMPS},
    UNIQUE (document_kind, reference_id),
    CHECK (quantity_milli > 0),
    CHECK (amount_cents >= 0)
)
"""

HANDLING_INDEXES = (
    "CREATE INDEX handling_rate_kind ON handling_rate (document_kind, effective_from)",
    "CREATE INDEX handling_charge_period ON handling_charge (period_start, period_end)",
)

HANDLING_SCHEMA = Migration(
    version=8,
    name="handling",
    statements=(HANDLING_RATE, HANDLING_CHARGE, *HANDLING_INDEXES),
)
