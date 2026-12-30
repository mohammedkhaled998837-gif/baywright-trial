"""Version 5: what holding stock costs.

Two tables. A storage rate is the tariff: cents per unit per day for a kind of
location, dated from the day it starts. A storage charge is one issued line: a
period, a location, an item and a lot, the quantity-days it held, the rate that
priced it, and the amount. The rate is copied onto the charge rather than read
through it, so a later price change cannot rewrite a charge already issued.

Quantity-days is the billable quantity: a unit held for a day is one, a unit held
for half a day is half, and ten units held for three days are thirty. The column
is in milli-units of that quantity, the same scale the ledger uses, so the figure
is exact until the amount is rounded once, at the end.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, ITEM_REFERENCE, STAMPS, STATUS

STORAGE_RATE = f"""
CREATE TABLE storage_rate (
    {IDENTIFIER},
    location_kind TEXT NOT NULL,
    cents_per_unit_day INTEGER NOT NULL,
    currency TEXT NOT NULL,
    effective_from TEXT NOT NULL,
    {STATUS},
    {STAMPS},
    UNIQUE (location_kind, effective_from),
    CHECK (cents_per_unit_day >= 0),
    CHECK (length(currency) = 3)
)
"""

STORAGE_CHARGE = f"""
CREATE TABLE storage_charge (
    {IDENTIFIER},
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    days INTEGER NOT NULL,
    location_id TEXT NOT NULL REFERENCES location(id),
    {ITEM_REFERENCE},
    lot_id TEXT REFERENCES lot(id),
    quantity_days_milli INTEGER NOT NULL,
    cents_per_unit_day INTEGER NOT NULL,
    currency TEXT NOT NULL,
    amount_cents INTEGER NOT NULL,
    {STAMPS},
    UNIQUE (period_start, period_end, location_id, item_id, lot_id),
    CHECK (period_end > period_start),
    CHECK (days >= 1),
    CHECK (quantity_days_milli >= 0),
    CHECK (amount_cents >= 0)
)
"""

BILLING_INDEXES = (
    "CREATE INDEX storage_rate_lookup ON storage_rate (location_kind, effective_from)",
    "CREATE INDEX storage_charge_period ON storage_charge (period_start, period_end)",
    "CREATE INDEX storage_charge_location ON storage_charge (location_id, period_start)",
    "CREATE INDEX storage_charge_item ON storage_charge (item_id, period_start)",
)

BILLING_SCHEMA = Migration(
    version=5,
    name="billing",
    statements=(STORAGE_RATE, STORAGE_CHARGE, *BILLING_INDEXES),
)
