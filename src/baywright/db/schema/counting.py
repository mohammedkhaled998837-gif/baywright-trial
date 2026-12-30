"""Version 6: counting what is actually on the shelf.

A cycle count is a document like a receipt: a header naming the location, and one
line per item and lot the ledger says is there. Each line carries the expected
quantity the ledger reported and the quantity the counter found, and the
difference between them is not stored: it is the subtraction of two numbers, so
it cannot drift from them.

Posting a count writes one correction per non-zero variance into the same ledger
every other movement uses. That keeps one answer to "how much is there": the sum
of the moves, corrected by a move, never edited in place.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, ITEM_REFERENCE, STAMPS, STATUS

CYCLE_COUNT = f"""
CREATE TABLE cycle_count (
    {IDENTIFIER},
    number TEXT NOT NULL UNIQUE,
    location_id TEXT NOT NULL REFERENCES location(id),
    {STATUS},
    posted_at TEXT,
    note TEXT,
    {STAMPS}
)
"""

CYCLE_COUNT_LINE = f"""
CREATE TABLE cycle_count_line (
    {IDENTIFIER},
    count_id TEXT NOT NULL REFERENCES cycle_count(id),
    line_no INTEGER NOT NULL,
    {ITEM_REFERENCE},
    lot_id TEXT REFERENCES lot(id),
    expected_milli INTEGER NOT NULL,
    counted_milli INTEGER,
    {STAMPS},
    UNIQUE (count_id, line_no),
    UNIQUE (count_id, item_id, lot_id),
    CHECK (line_no >= 1),
    CHECK (expected_milli >= 0),
    CHECK (counted_milli IS NULL OR counted_milli >= 0)
)
"""

COUNTING_INDEXES = (
    "CREATE INDEX cycle_count_status ON cycle_count (status, number)",
    "CREATE INDEX cycle_count_location ON cycle_count (location_id, created_at)",
    "CREATE INDEX cycle_count_line_count ON cycle_count_line (count_id, line_no)",
)

COUNTING_SCHEMA = Migration(
    version=6,
    name="counting",
    statements=(CYCLE_COUNT, CYCLE_COUNT_LINE, *COUNTING_INDEXES),
)
