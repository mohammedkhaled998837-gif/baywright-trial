"""Version 32. Owner counts, billing corrections and supplemental invoices."""

from baywright.db.migrations import Migration
from baywright.db.schema.billing import BILLING_INDEXES
from baywright.db.schema.corrections import SPLIT_STORAGE, _history
from baywright.db.schema.counting import COUNTING_INDEXES, CYCLE_COUNT_LINE
from baywright.db.schema.ownership import ON_HAND

# Retain the identity and history of each old count line. A single owner
# can be inferred for an unfinished line only when its balance is unambiguous.
OWNER_LINES = CYCLE_COUNT_LINE.replace("UNIQUE (count_id, item_id, lot_id),", "").replace(
    "UNIQUE (count_id, line_no)", "owner_id TEXT REFERENCES partner(id), UNIQUE (count_id, line_no)"
)
# A transfer can carry units from several receipts. Preserve the original
# movement, including its timestamp, and attribute only the units traced to
# the receipt. Both pricing and availability read this same split.
OWNED_MOVES = """
CREATE VIEW owned_move AS
SELECT m.id,m.occurred_at,m.kind,m.item_id,m.lot_id,m.location_id,m.reference_type,
       m.reference_id,m.owner_id,m.quantity_milli-COALESCE(a.units,0) AS quantity_milli,
       '' AS receipt_id,NULL AS assigned_at
FROM stock_move m LEFT JOIN (
   SELECT move_id,SUM(quantity_milli) AS units FROM move_assignment GROUP BY move_id
) a ON a.move_id=m.id WHERE m.quantity_milli<>COALESCE(a.units,0)
UNION ALL
SELECT m.id||a.receipt_id,m.occurred_at,m.kind,m.item_id,m.lot_id,m.location_id,m.reference_type,
       m.reference_id,a.owner_id,a.quantity_milli,a.receipt_id,a.assigned_at
FROM move_assignment a JOIN stock_move m ON m.id=a.move_id
"""
OWNED_STOCK = ON_HAND.replace("FROM stock_move", "FROM owned_move")
# Newly owned storage may be on a shelf already billed for this customer.
# Give the additional line its own receipt key without merging into a live bill.
RECEIPT_STORAGE = SPLIT_STORAGE.replace(
    "UNIQUE (period_start", "receipt_id TEXT NOT NULL DEFAULT '', UNIQUE (period_start"
).replace("owner_id, segment_start)", "owner_id, segment_start,receipt_id)")


REPAIRS_SCHEMA = Migration(
    version=32,
    name="repairs",
    rebuilds_parent=True,
    statements=(
        """CREATE TABLE move_assignment(
           move_id TEXT NOT NULL REFERENCES stock_move(id),
           receipt_id TEXT NOT NULL REFERENCES receipt(id),
           owner_id TEXT NOT NULL REFERENCES partner(id),
           quantity_milli INTEGER NOT NULL,assigned_at TEXT NOT NULL,
           PRIMARY KEY(move_id,receipt_id))""",
        "DROP VIEW stock_on_hand",
        OWNED_MOVES,
        OWNED_STOCK,
        RECEIPT_STORAGE,
        "INSERT INTO storage_charge_new SELECT *,'' FROM storage_charge",
        "DROP TABLE storage_charge",
        "ALTER TABLE storage_charge_new RENAME TO storage_charge",
        *BILLING_INDEXES[1:],
        "ALTER TABLE past_storage_charge RENAME TO old_charges",
        "DROP INDEX history_storage_charge",
        *_history("storage_charge"),
        """INSERT INTO past_storage_charge
           SELECT id,period_start,period_end,days,location_id,item_id,lot_id,quantity_days_milli,
                  cents_per_unit_day,currency,amount_cents,created_at,updated_at,owner_id,
                  segment_start,segment_end,rate_id,'',until_at FROM old_charges ORDER BY rowid""",
        "DROP TABLE old_charges",
        "ALTER TABLE storage_terms ADD COLUMN by_milli INTEGER",
        "ALTER TABLE cycle_count_line RENAME TO old_lines",
        "ALTER TABLE past_cycle_count_line RENAME TO old_history",
        OWNER_LINES,
        "INSERT INTO cycle_count_line SELECT *,NULL FROM old_lines",
        """UPDATE cycle_count_line AS l SET owner_id=(
            SELECT MIN(s.owner_id) FROM stock_on_hand s JOIN cycle_count c
            ON c.location_id=s.location_id WHERE c.id=l.count_id AND c.status='draft'
            AND s.item_id=l.item_id AND s.lot_id IS l.lot_id HAVING COUNT(*)=1)""",
        "DROP TABLE old_lines",
        "DROP INDEX history_cycle_count_line",
        COUNTING_INDEXES[-1],
        """CREATE UNIQUE INDEX count_balance ON cycle_count_line
           (count_id,item_id,IFNULL(lot_id,''),IFNULL(owner_id,''))""",
        *_history("cycle_count_line"),
        """INSERT INTO past_cycle_count_line
           SELECT id,count_id,line_no,item_id,lot_id,expected_milli,counted_milli,
                  created_at,updated_at,NULL,until_at FROM old_history""",
        "DROP TABLE old_history",
        """CREATE TABLE pricing_run (
           id INTEGER PRIMARY KEY,
           source TEXT NOT NULL, period_start TEXT NOT NULL, period_end TEXT NOT NULL,
           run_at TEXT NOT NULL, missing TEXT NOT NULL
        )""",
        "CREATE INDEX priced_period ON pricing_run(source,period_start,period_end)",
        """INSERT INTO pricing_run
           SELECT NULL,'storage',period_start,period_end,MIN(created_at),'[]'
           FROM storage_charge GROUP BY period_start,period_end""",
        """INSERT INTO pricing_run
           SELECT NULL,'handling',period_start,period_end,MIN(created_at),'[]'
           FROM handling_charge GROUP BY period_start,period_end""",
        "DROP INDEX live_period",
        """CREATE TRIGGER one_live_bill BEFORE INSERT ON invoice_line
           WHEN EXISTS (SELECT 1 FROM invoice_line l JOIN invoice i ON i.id=l.invoice_id
                        WHERE l.source=NEW.source AND l.source_id=NEW.source_id
                        AND i.voided_at IS NULL)
           BEGIN SELECT RAISE(ABORT,'charge already invoiced'); END""",
    ),
)
