"""Version 1: the audit trail, the warehouse record and the settings table.

The audit table is the first thing the schema creates because no mutation in
Baywright is allowed to happen without an actor, and the audit row is written in
the same transaction as the change it describes.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

# The column shapes every table in the schema repeats. Declaring them once
# keeps a rename or a type change from touching four CREATE statements.
IDENTIFIER: str = "id TEXT PRIMARY KEY"
STAMPS: str = "created_at TEXT NOT NULL, updated_at TEXT NOT NULL"
CODE: str = "code TEXT NOT NULL UNIQUE"
NAME: str = "name TEXT NOT NULL"
STATUS: str = "status TEXT NOT NULL"
# A document line names the item it is about, and the foreign key is written the
# same way in every table that has one.
ITEM_REFERENCE: str = "item_id TEXT NOT NULL REFERENCES item(id)"

AUDIT_LOG = f"""
CREATE TABLE audit_log (
    {IDENTIFIER},
    occurred_at TEXT NOT NULL,
    actor TEXT NOT NULL CHECK (length(trim(actor)) > 0),
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '{{}}',
    request_id TEXT
)
"""

AUDIT_INDEXES = (
    "CREATE INDEX audit_log_entity ON audit_log (entity, entity_id, occurred_at)",
    "CREATE INDEX audit_log_actor ON audit_log (actor, occurred_at)",
)

WAREHOUSE = f"""
CREATE TABLE warehouse (
    {IDENTIFIER},
    {CODE},
    {NAME},
    timezone_offset_hours INTEGER NOT NULL DEFAULT 0
        CHECK (timezone_offset_hours BETWEEN -12 AND 14),
    {STAMPS}
)
"""

SETTINGS = """
CREATE TABLE setting (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""

CORE_SCHEMA = Migration(
    version=1,
    name="core",
    statements=(AUDIT_LOG, *AUDIT_INDEXES, WAREHOUSE, SETTINGS),
)
