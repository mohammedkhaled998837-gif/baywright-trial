"""Version 29. Customer stock, per-customer bills and open-order reservations.

The original receipt recorded only a supplier. Neither that partner nor a bill
issued for the entire warehouse identifies the owner of old shelf stock.
"""

from baywright.db.migrations import Migration
from baywright.db.schema.billing import BILLING_INDEXES
from baywright.db.schema.core import IDENTIFIER, ITEM_REFERENCE, STAMPS

ON_HAND = """
CREATE VIEW stock_on_hand AS
SELECT m.item_id, m.lot_id, m.location_id, m.owner_id,
       SUM(m.quantity_milli) AS quantity_milli,
       l.expires_at, l.received_at, l.status AS lot_status
FROM stock_move m LEFT JOIN lot l ON l.id = m.lot_id
GROUP BY m.item_id, m.lot_id, m.location_id, m.owner_id
HAVING SUM(m.quantity_milli) <> 0
"""

# SQLite cannot drop a UNIQUE constraint in place. Copy all original columns,
# preserving primary keys, dates, taxes, adjustments and invoice references.
INVOICE = f"""
CREATE TABLE invoice_new (
    {IDENTIFIER},
    number TEXT NOT NULL UNIQUE,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    currency TEXT NOT NULL,
    total_cents INTEGER NOT NULL CHECK (total_cents >= 0),
    issued_at TEXT NOT NULL,
    {STAMPS},
    subtotal_cents INTEGER NOT NULL DEFAULT 0,
    tax_basis_points INTEGER NOT NULL DEFAULT 0,
    tax_cents INTEGER NOT NULL DEFAULT 0,
    voided_at TEXT,
    void_reason TEXT,
    customer_id TEXT REFERENCES partner(id),
    disputed_at TEXT,
    dispute_reason TEXT,
    due_on TEXT,
    UNIQUE (period_start, period_end, customer_id)
)
"""

STORAGE = f"""
CREATE TABLE storage_charge_new (
    {IDENTIFIER},
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    days INTEGER NOT NULL CHECK (days >= 1),
    location_id TEXT NOT NULL REFERENCES location(id),
    {ITEM_REFERENCE},
    lot_id TEXT REFERENCES lot(id),
    quantity_days_milli INTEGER NOT NULL CHECK (quantity_days_milli >= 0),
    cents_per_unit_day INTEGER NOT NULL,
    currency TEXT NOT NULL,
    amount_cents INTEGER NOT NULL CHECK (amount_cents >= 0),
    {STAMPS},
    owner_id TEXT REFERENCES partner(id),
    UNIQUE (period_start, period_end, location_id, item_id, lot_id, owner_id),
    CHECK (period_end > period_start)
)
"""

RESERVATION = f"""
CREATE TABLE reservation (
    order_id TEXT NOT NULL REFERENCES outbound_order(id),
    line_no INTEGER NOT NULL,
    {ITEM_REFERENCE},
    lot_id TEXT REFERENCES lot(id),
    location_id TEXT NOT NULL REFERENCES location(id),
    quantity_milli INTEGER NOT NULL CHECK (quantity_milli > 0),
    FOREIGN KEY (order_id, line_no) REFERENCES order_line(order_id, line_no)
)
"""

OWNERSHIP_SCHEMA = Migration(
    version=29,
    name="stock_ownership_and_reservations",
    rebuilds_parent=True,
    statements=(
        "ALTER TABLE receipt ADD COLUMN customer_id TEXT REFERENCES partner(id)",
        "ALTER TABLE stock_move ADD COLUMN owner_id TEXT REFERENCES partner(id)",
        # The only old stock explicitly tied to a customer is an order still in staging.
        # Do not relabel a mixed or subsequently depleted staging balance.
        """
        UPDATE stock_move AS m SET owner_id = (
            SELECT customer_id FROM outbound_order WHERE id = m.reference_id
        )
        WHERE m.kind = 'pick' AND m.reference_type = 'order' AND m.quantity_milli > 0
        AND EXISTS (SELECT 1 FROM outbound_order o
                    WHERE o.id = m.reference_id AND o.status = 'picked')
        AND m.location_id IN (SELECT id FROM location WHERE kind = 'staging')
        AND NOT EXISTS (
            SELECT 1 FROM stock_move x
            WHERE x.item_id = m.item_id AND x.lot_id IS m.lot_id
              AND x.location_id = m.location_id AND x.quantity_milli < 0
              AND x.occurred_at >= m.occurred_at
        )
        """,
        "CREATE INDEX stock_owner ON stock_move (owner_id, item_id, lot_id, location_id)",
        "DROP VIEW stock_on_hand",
        ON_HAND,
        STORAGE,
        "INSERT INTO storage_charge_new SELECT *, NULL FROM storage_charge",
        "DROP TABLE storage_charge",
        "ALTER TABLE storage_charge_new RENAME TO storage_charge",
        *BILLING_INDEXES[1:],
        INVOICE,
        "INSERT INTO invoice_new SELECT * FROM invoice",
        "DROP TABLE invoice",
        "ALTER TABLE invoice_new RENAME TO invoice",
        "CREATE INDEX invoice_customer ON invoice (customer_id, issued_at)",
        "CREATE INDEX invoice_due ON invoice (due_on)",
        "CREATE INDEX invoice_line_source ON invoice_line (source, source_id)",
        RESERVATION,
        "CREATE INDEX reserved_order ON reservation (order_id)",
        "CREATE INDEX reserved_stock ON reservation (item_id, lot_id, location_id)",
    ),
)
