"""Version 27: the level an item should be reordered at.

Every warehouse has a number in somebody's head for each line: when the shelf gets down to
this much, buy more. It stays in the head until the person who knows it is on holiday, and
then the shelf runs out. Writing it on the item turns a memory into a rule the reports can
apply, and it costs one nullable column.

Nullable on purpose: an item nobody has set a level for is not an item to reorder at zero,
it is an item nobody has decided about, and the page says which is which rather than
flooding the list with everything.
"""

from __future__ import annotations

from baywright.db.migrations import Migration

ITEM_REORDER_SCHEMA = Migration(
    version=27,
    name="item_reorder",
    statements=("ALTER TABLE item ADD COLUMN reorder_point_milli INTEGER",),
)
