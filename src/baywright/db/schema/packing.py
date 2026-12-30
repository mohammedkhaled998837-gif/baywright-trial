"""Version 7: confirming that a picked order is packed.

Picking ends with stock in staging; shipping takes it out of the building. Between
them a person puts the goods in a box, and until now nothing recorded that step,
so a shipment could leave without anyone having checked what was in the tote.

A pack confirmation is one row per order: how much was packed and when. It is not
a status, because the order's own status already says where it is; it is evidence
that somebody looked at the contents, and shipping asks for it.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS

PACK_CONFIRMATION = f"""
CREATE TABLE pack_confirmation (
    {IDENTIFIER},
    order_id TEXT NOT NULL UNIQUE REFERENCES outbound_order(id),
    quantity_milli INTEGER NOT NULL,
    packed_at TEXT NOT NULL,
    {STAMPS},
    CHECK (quantity_milli > 0)
)
"""

PACKING_INDEXES = ("CREATE INDEX pack_confirmation_order ON pack_confirmation (order_id)",)

PACKING_SCHEMA = Migration(
    version=7,
    name="packing",
    statements=(PACK_CONFIRMATION, *PACKING_INDEXES),
)
