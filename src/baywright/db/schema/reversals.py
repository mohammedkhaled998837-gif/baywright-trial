"""Version 31. Reversible applications, restored debts and tax on additional charges."""

from baywright.db.migrations import Migration
from baywright.db.schema.core import IDENTIFIER, STAMPS
from baywright.db.schema.corrections import ACTION_ENTRIES

# The original application and its reversal each have two opposing legs.
REVISED_ACTIONS = (
    ACTION_ENTRIES
    + """
UNION ALL
SELECT c.id,a.invoice_id,'cancel-apply',c.reason,c.occurred_at,-a.amount_cents
FROM application_cancel c JOIN invoice_action a ON a.id=c.application_id
UNION ALL
SELECT c.id,a.target_id,'cancel-applied',c.reason,c.occurred_at,a.amount_cents
FROM application_cancel c JOIN invoice_action a ON a.id=c.application_id
"""
)

# Record the loss, its reversal and, when a recovery was mistyped, its reinstatement.
# Cash reports and statements need the dates. Loss reports need the remaining portion.
LOSS_ENTRIES = """
CREATE VIEW writeoff_entry AS
SELECT id, invoice_id, amount_cents, currency, reason, written_off_at, id AS original_id
FROM invoice_writeoff
UNION ALL
SELECT r.id,w.invoice_id,-r.amount_cents,w.currency,r.reason,r.occurred_at,w.id
FROM debt_restoration r JOIN invoice_writeoff w ON w.id=r.writeoff_id
UNION ALL
SELECT a.id,w.invoice_id,r.amount_cents,w.currency,a.reason,a.occurred_at,w.id
FROM debt_restoration r JOIN invoice_writeoff w ON w.id=r.writeoff_id
JOIN invoice_action a ON a.payment_id=r.payment_id
"""

REMAINING_LOSSES = """
CREATE VIEW remaining_writeoff AS
SELECT w.id,w.invoice_id,w.currency,w.reason,w.written_off_at, SUM(e.amount_cents) AS amount_cents
FROM invoice_writeoff w JOIN writeoff_entry e ON e.original_id=w.id
GROUP BY w.id HAVING SUM(e.amount_cents)>0
"""

REVERSALS_SCHEMA = Migration(
    version=31,
    name="invoice_reversals",
    statements=(
        (
            "ALTER TABLE invoice_fee ADD COLUMN taxable INTEGER NOT NULL DEFAULT 0 "
            "CHECK(taxable IN (0,1))"
        ),
        "ALTER TABLE invoice_fee ADD COLUMN tax_cents INTEGER NOT NULL DEFAULT 0",
        f"""CREATE TABLE application_cancel (
            {IDENTIFIER},
            application_id TEXT NOT NULL UNIQUE REFERENCES invoice_action(id),
            occurred_at TEXT NOT NULL,
            reason TEXT NOT NULL CHECK(length(trim(reason))>0),
            {STAMPS}
        )""",
        f"""CREATE TABLE debt_restoration (
            {IDENTIFIER},
            writeoff_id TEXT NOT NULL REFERENCES invoice_writeoff(id),
            payment_id TEXT REFERENCES invoice_payment(id),
            amount_cents INTEGER NOT NULL CHECK(amount_cents>0),
            occurred_at TEXT NOT NULL,
            reason TEXT NOT NULL CHECK(length(trim(reason))>0),
            {STAMPS}
        )""",
        "CREATE INDEX restoration_loss ON debt_restoration(writeoff_id)",
        "CREATE INDEX restoration_payment ON debt_restoration(payment_id)",
        "DROP VIEW action_entry",
        REVISED_ACTIONS,
        LOSS_ENTRIES,
        REMAINING_LOSSES,
    ),
)
