"""Version 4: customer orders, the demand stock is allocated against.

An order is a document like a receipt: a header, its lines, and a status that
says whether it is still being built, waiting for stock, or closed. Lines carry
a quantity in milli-units, the same unit the ledger uses, so allocation compares
two numbers rather than converting between them.

Nothing here reserves stock. Allocation reads the ledger and proposes; picking
writes the moves. A reservation column would be a second place a quantity lives,
and the two would drift.
"""

from __future__ import annotations

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, ITEM_REFERENCE, STAMPS, STATUS

OUTBOUND_ORDER = f"""
CREATE TABLE outbound_order (
    {IDENTIFIER},
    number TEXT NOT NULL UNIQUE,
    customer_id TEXT NOT NULL REFERENCES partner(id),
    {STATUS},
    requested_at TEXT,
    note TEXT,
    {STAMPS}
)
"""

ORDER_LINE = f"""
CREATE TABLE order_line (
    {IDENTIFIER},
    order_id TEXT NOT NULL REFERENCES outbound_order(id),
    line_no INTEGER NOT NULL,
    {ITEM_REFERENCE},
    quantity_milli INTEGER NOT NULL,
    {STAMPS},
    UNIQUE (order_id, line_no),
    CHECK (line_no >= 1),
    CHECK (quantity_milli > 0)
)
"""

OUTBOUND_INDEXES = (
    "CREATE INDEX outbound_order_status ON outbound_order (status, number)",
    "CREATE INDEX outbound_order_customer ON outbound_order (customer_id, created_at)",
    "CREATE INDEX order_line_order ON order_line (order_id, line_no)",
    "CREATE INDEX order_line_item ON order_line (item_id)",
)

OUTBOUND_SCHEMA = Migration(
    version=4,
    name="outbound",
    statements=(OUTBOUND_ORDER, ORDER_LINE, *OUTBOUND_INDEXES),
)
