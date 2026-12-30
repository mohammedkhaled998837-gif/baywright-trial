"""Version 2: the master data every document refers to.

Items, locations, partners and lots. Each carries a status rather than being
deleted, because a receipt from last month still has to name the item it
received even after that item is retired from picking.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import (
    CODE,
    IDENTIFIER,
    ITEM_REFERENCE,
    NAME,
    STAMPS,
    STATUS,
)

ITEM = f"""
CREATE TABLE item (
    {IDENTIFIER},
    sku TEXT NOT NULL UNIQUE,
    {NAME},
    uom TEXT NOT NULL,
    handling_class TEXT NOT NULL,
    storage_requirement TEXT NOT NULL,
    weight_grams INTEGER,
    units_per_case INTEGER,
    shelf_life_days INTEGER,
    {STATUS},
    {STAMPS},
    CHECK (weight_grams IS NULL OR weight_grams >= 0),
    CHECK (units_per_case IS NULL OR units_per_case >= 2),
    CHECK (shelf_life_days IS NULL OR shelf_life_days >= 1)
)
"""

LOCATION = f"""
CREATE TABLE location (
    {IDENTIFIER},
    {CODE},
    kind TEXT NOT NULL,
    aisle INTEGER NOT NULL,
    bay INTEGER NOT NULL,
    level INTEGER NOT NULL,
    capacity_milli INTEGER NOT NULL,
    max_lots INTEGER NOT NULL DEFAULT 1,
    allow_mixed_items INTEGER NOT NULL DEFAULT 0,
    allow_mixed_lots INTEGER NOT NULL DEFAULT 1,
    storage_requirement TEXT,
    {STATUS},
    {STAMPS},
    CHECK (capacity_milli > 0),
    CHECK (max_lots >= 1),
    CHECK (aisle >= 0 AND bay >= 0 AND level >= 0)
)
"""

PARTNER = f"""
CREATE TABLE partner (
    {IDENTIFIER},
    {CODE},
    {NAME},
    roles TEXT NOT NULL,
    email TEXT,
    {STATUS},
    {STAMPS}
)
"""

LOT = f"""
CREATE TABLE lot (
    {IDENTIFIER},
    code TEXT NOT NULL,
    {ITEM_REFERENCE},
    supplier_id TEXT REFERENCES partner(id),
    received_at TEXT NOT NULL,
    expires_at TEXT,
    {STATUS},
    {STAMPS},
    UNIQUE (item_id, code),
    CHECK (expires_at IS NULL OR expires_at > received_at)
)
"""

MASTER_DATA_INDEXES = (
    "CREATE INDEX item_status ON item (status, sku)",
    "CREATE INDEX location_kind ON location (kind, aisle, bay, level)",
    "CREATE INDEX partner_roles ON partner (status, code)",
    "CREATE INDEX lot_item ON lot (item_id, expires_at)",
    "CREATE INDEX lot_supplier ON lot (supplier_id)",
    "CREATE INDEX lot_expiry ON lot (expires_at)",
)

MASTER_DATA_SCHEMA = Migration(
    version=2,
    name="master-data",
    statements=(ITEM, LOCATION, PARTNER, LOT, *MASTER_DATA_INDEXES),
)
