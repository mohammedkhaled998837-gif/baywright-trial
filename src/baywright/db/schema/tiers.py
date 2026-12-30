"""Version 10: tiered storage tariffs.

A tariff can price the first block of usage differently from the rest, which is
how a contract says "the first hundred unit-days are cheap and everything after
that costs more". A tier belongs to one rate, names the ceiling of its block in
milli-unit-days, and the last tier has no ceiling. The tiers are read with the
rate, so a bill can always be recomputed from the tariff that was in force.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS

STORAGE_RATE_TIER = f"""
CREATE TABLE storage_rate_tier (
    {IDENTIFIER},
    rate_id TEXT NOT NULL REFERENCES storage_rate(id),
    up_to_milli INTEGER,
    cents_per_unit_day INTEGER NOT NULL,
    {STAMPS},
    UNIQUE (rate_id, up_to_milli),
    CHECK (up_to_milli IS NULL OR up_to_milli > 0),
    CHECK (cents_per_unit_day >= 0)
)
"""

TIER_INDEXES = ("CREATE INDEX storage_rate_tier_rate ON storage_rate_tier (rate_id, up_to_milli)",)

TIERS_SCHEMA = Migration(
    version=10,
    name="tiers",
    statements=(STORAGE_RATE_TIER, *TIER_INDEXES),
)
