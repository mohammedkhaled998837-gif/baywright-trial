"""Version 26: why a lot was taken out of circulation.

A lot on hold stops allocation the moment its status changes, and the status is the whole
record: nobody wrote down whether it was held because a pallet was damaged, because the
paperwork disagreed, or because a customer complained. The person who has to decide what to
do with it is left with a code and no story.

Both columns are nullable, and they are cleared when the lot goes back into circulation: a
reason that outlived the hold would make every later reader think the doubt is still open.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

LOT_HOLD_REASON_SCHEMA = Migration(
    version=26,
    name="lot_hold_reason",
    statements=(
        "ALTER TABLE lot ADD COLUMN hold_at TEXT",
        "ALTER TABLE lot ADD COLUMN hold_reason TEXT",
    ),
)
