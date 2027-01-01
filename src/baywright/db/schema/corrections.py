"""Version 30. Live invoice periods, dated corrections and warehouse row history."""

from string import Template

from baywright.db.migrations import Migration
from baywright.db.schema.billing import BILLING_INDEXES
from baywright.db.schema.core import IDENTIFIER, STAMPS
from baywright.db.schema.ownership import INVOICE, STORAGE

# Reuse the exact v29 layouts, including column order for the copy.
LIVE_INVOICE = INVOICE.replace(",\n    UNIQUE (period_start, period_end, customer_id)", "")
SPLIT_STORAGE = STORAGE.replace(
    "UNIQUE (period_start, period_end, location_id, item_id, lot_id, owner_id)",
    """segment_start TEXT, segment_end TEXT, rate_id TEXT REFERENCES storage_rate(id),
    UNIQUE (period_start, period_end, location_id, item_id, lot_id, owner_id, segment_start)""",
)

ACTIONS = f"""
CREATE TABLE invoice_action (
    {IDENTIFIER},
    invoice_id TEXT NOT NULL REFERENCES invoice(id),
    kind TEXT NOT NULL CHECK(kind IN ('refund','cancel-payment','cancel-refund','apply','debit')),
    amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
    tax_cents INTEGER NOT NULL DEFAULT 0,
    reason TEXT NOT NULL CHECK(length(trim(reason)) > 0),
    occurred_at TEXT NOT NULL,
    payment_id TEXT UNIQUE REFERENCES invoice_payment(id),
    refund_id TEXT UNIQUE REFERENCES invoice_action(id),
    target_id TEXT REFERENCES invoice(id),
    {STAMPS},
    CHECK ((kind='cancel-payment') = (payment_id IS NOT NULL)),
    CHECK ((kind='cancel-refund') = (refund_id IS NOT NULL)),
    CHECK ((kind='apply') = (target_id IS NOT NULL))
)
"""

ACTIVE_PAYMENTS = """
CREATE VIEW active_payment AS
SELECT p.* FROM invoice_payment p
WHERE NOT EXISTS (SELECT 1 FROM invoice_action a WHERE a.payment_id = p.id)
"""

# A single customer transfer between bills has two legs, and no cash movement.
ACTION_ENTRIES = """
CREATE VIEW action_entry AS
SELECT id, invoice_id, kind, reason, occurred_at,
       CASE WHEN kind='cancel-refund' THEN -amount_cents ELSE amount_cents END AS cents
FROM invoice_action
UNION ALL
SELECT id, target_id, 'applied', reason, occurred_at, -amount_cents
FROM invoice_action WHERE target_id IS NOT NULL
"""

VERSIONED = (
    "item",
    "location",
    "partner",
    "lot",
    "receipt",
    "receipt_line",
    "outbound_order",
    "order_line",
    "cycle_count",
    "cycle_count_line",
    "invoice",
    "storage_charge",
    "handling_charge",
)


def _history(table: str) -> tuple[str, ...]:
    """Save the preceding row under the instant it ceased to apply."""
    return (
        Template(
            "CREATE TABLE past_$table AS SELECT *, '' AS until_at FROM $table WHERE 0"
        ).substitute(table=table),
        f"CREATE INDEX history_{table} ON past_{table}(id, until_at)",
        Template("""CREATE TRIGGER preserve_$table BEFORE UPDATE ON $table
        WHEN NEW.updated_at <> OLD.updated_at
        BEGIN
            INSERT INTO past_$table
            SELECT *, NEW.updated_at FROM $table WHERE id = OLD.id;
        END""").substitute(table=table),
    )


# Reconstruct state transitions recorded before the history triggers existed.
# A void has its own timestamp. Closed disputes survive only in the audit log.
INVOICE_HISTORY = """
WITH changes AS (
    SELECT entity_id AS id, occurred_at AS stamp, rowid AS seq, action,
           CASE WHEN json_valid(detail) THEN json_extract(detail, '$.reason') END AS reason
    FROM audit_log WHERE entity='invoice' AND action IN ('dispute','resolve')
    UNION ALL
    SELECT id, disputed_at, 0, 'dispute', dispute_reason FROM invoice i
    WHERE disputed_at IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM audit_log WHERE entity='invoice' AND entity_id=i.id AND action='dispute'
    )
    UNION ALL
    SELECT id, voided_at, 0, 'void', void_reason FROM invoice WHERE voided_at IS NOT NULL
), states AS (
    SELECT id, stamp, LAG(stamp) OVER w AS previous, LAG(action) OVER w AS action,
           LAG(reason) OVER w AS reason
    FROM changes WINDOW w AS (PARTITION BY id ORDER BY stamp,seq)
)
INSERT INTO past_invoice
SELECT i.id, i.number, i.period_start, i.period_end, i.currency, i.total_cents, i.issued_at,
       i.created_at, COALESCE(s.previous, i.created_at), i.subtotal_cents, i.tax_basis_points,
       i.tax_cents, NULL, NULL, i.customer_id,
       CASE WHEN s.action='dispute' THEN s.previous END,
       CASE WHEN s.action='dispute' THEN s.reason END, i.due_on, s.stamp
FROM states s JOIN invoice i ON i.id=s.id
"""


CORRECTIONS_SCHEMA = Migration(
    version=30,
    name="billing_corrections",
    rebuilds_parent=True,
    statements=(
        LIVE_INVOICE,
        "INSERT INTO invoice_new SELECT * FROM invoice",
        "DROP TABLE invoice",
        "ALTER TABLE invoice_new RENAME TO invoice",
        "CREATE INDEX invoice_customer ON invoice (customer_id, issued_at)",
        "CREATE INDEX invoice_due ON invoice (due_on)",
        (
            "CREATE UNIQUE INDEX live_period ON invoice(period_start,period_end,customer_id) "
            "WHERE voided_at IS NULL"
        ),
        SPLIT_STORAGE,
        (
            "INSERT INTO storage_charge_new SELECT *, period_start, period_end, NULL "
            "FROM storage_charge"
        ),
        "DROP TABLE storage_charge",
        "ALTER TABLE storage_charge_new RENAME TO storage_charge",
        *BILLING_INDEXES[1:],
        # Retain legacy prices verbatim. Match a tariff only when the saved price agrees.
        """UPDATE storage_charge AS s SET rate_id=(
            SELECT r.id FROM storage_rate r JOIN location l ON l.kind=r.location_kind
            WHERE l.id=s.location_id AND r.effective_from<=s.period_start
            AND r.cents_per_unit_day=s.cents_per_unit_day AND r.currency=s.currency
            ORDER BY r.effective_from DESC LIMIT 1
        )""",
        "ALTER TABLE invoice_credit ADD COLUMN tax_cents INTEGER NOT NULL DEFAULT 0",
        "ALTER TABLE invoice_credit ADD COLUMN includes_tax INTEGER NOT NULL DEFAULT 1",
        # Old credit amounts were gross. Allocate rounded cumulative tax, preserving every cent.
        """WITH portions AS (
            SELECT c.id, i.total_cents AS gross, i.tax_cents AS tax, c.amount_cents AS amount,
                   SUM(c.amount_cents) OVER (PARTITION BY c.invoice_id ORDER BY c.rowid) AS running
            FROM invoice_credit c JOIN invoice i ON i.id=c.invoice_id WHERE i.total_cents>0
        )
        UPDATE invoice_credit SET tax_cents=COALESCE((
            SELECT (running*tax+gross/2)/gross - ((running-amount)*tax+gross/2)/gross
            FROM portions WHERE portions.id=invoice_credit.id),0)""",
        "ALTER TABLE handling_charge ADD COLUMN rate_parts TEXT NOT NULL DEFAULT '[]'",
        ACTIONS,
        "CREATE INDEX action_bill ON invoice_action(invoice_id, occurred_at)",
        ACTIVE_PAYMENTS,
        ACTION_ENTRIES,
        """CREATE TABLE lot_start (
            lot_id TEXT PRIMARY KEY REFERENCES lot(id),
            arrived_at TEXT NOT NULL
        )""",
        """CREATE TABLE storage_terms (
            charge_id TEXT PRIMARY KEY REFERENCES storage_charge(id),
            quantity_milli INTEGER, starts_on TEXT, free_days INTEGER NOT NULL,
            discount_points INTEGER NOT NULL, minimum_cents INTEGER NOT NULL
        )""",
        *(statement for table in VERSIONED for statement in _history(table)),
        INVOICE_HISTORY,
    ),
)
