"""Version 3: receiving and the stock ledger.

A receipt is a document: a header, its lines, and a posting step that turns the
document into stock. Posting writes one :table:`stock_move` row per line, and the
move table is the only place a quantity is allowed to live. Everything that
answers "how much is where" is a sum over moves, so a correction is another move
and never an edit to history.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, ITEM_REFERENCE, STAMPS, STATUS

RECEIPT = f"""
CREATE TABLE receipt (
    {IDENTIFIER},
    number TEXT NOT NULL UNIQUE,
    supplier_id TEXT NOT NULL REFERENCES partner(id),
    {STATUS},
    expected_at TEXT,
    posted_at TEXT,
    note TEXT,
    {STAMPS}
)
"""

RECEIPT_LINE = f"""
CREATE TABLE receipt_line (
    {IDENTIFIER},
    receipt_id TEXT NOT NULL REFERENCES receipt(id),
    line_no INTEGER NOT NULL,
    {ITEM_REFERENCE},
    lot_code TEXT,
    expires_at TEXT,
    quantity_milli INTEGER NOT NULL,
    {STAMPS},
    UNIQUE (receipt_id, line_no),
    CHECK (line_no >= 1),
    CHECK (quantity_milli > 0)
)
"""

STOCK_MOVE = f"""
CREATE TABLE stock_move (
    {IDENTIFIER},
    occurred_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    {ITEM_REFERENCE},
    lot_id TEXT REFERENCES lot(id),
    location_id TEXT REFERENCES location(id),
    quantity_milli INTEGER NOT NULL,
    reference_type TEXT NOT NULL,
    reference_id TEXT NOT NULL,
    note TEXT,
    {STAMPS},
    CHECK (quantity_milli <> 0)
)
"""

# What is where, as a sum over the ledger. A location of NULL means stock that
# has been posted but not yet put away, which is stock an operator can still
# find and must still place.
ON_HAND = """
CREATE VIEW stock_on_hand AS
SELECT
    stock_move.item_id AS item_id,
    stock_move.lot_id AS lot_id,
    stock_move.location_id AS location_id,
    SUM(stock_move.quantity_milli) AS quantity_milli,
    lot.expires_at AS expires_at,
    lot.received_at AS received_at,
    lot.status AS lot_status
FROM stock_move LEFT JOIN lot ON lot.id = stock_move.lot_id
GROUP BY stock_move.item_id, stock_move.lot_id, stock_move.location_id
HAVING SUM(stock_move.quantity_milli) <> 0
"""

STOCK_INDEXES = (
    "CREATE INDEX receipt_status ON receipt (status, number)",
    "CREATE INDEX receipt_supplier ON receipt (supplier_id, created_at)",
    "CREATE INDEX receipt_line_receipt ON receipt_line (receipt_id, line_no)",
    "CREATE INDEX receipt_line_item ON receipt_line (item_id)",
    "CREATE INDEX stock_move_item ON stock_move (item_id, lot_id)",
    "CREATE INDEX stock_move_location ON stock_move (location_id, item_id)",
    "CREATE INDEX stock_move_reference ON stock_move (reference_type, reference_id)",
    "CREATE INDEX stock_move_occurred ON stock_move (occurred_at)",
)

STOCK_SCHEMA = Migration(
    version=3,
    name="stock",
    statements=(RECEIPT, RECEIPT_LINE, STOCK_MOVE, ON_HAND, *STOCK_INDEXES),
)
