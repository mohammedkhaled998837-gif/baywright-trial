"""The ordered list of schema versions this build ships."""

from __future__ import annotations

from typing import Final

from baywright.db.migrations import Migration
from baywright.db.schema.billing import BILLING_SCHEMA
from baywright.db.schema.core import CORE_SCHEMA
from baywright.db.schema.corrections import CORRECTIONS_SCHEMA
from baywright.db.schema.counting import COUNTING_SCHEMA
from baywright.db.schema.credit_hold import CREDIT_HOLD_SCHEMA
from baywright.db.schema.credit_hold_review import CREDIT_HOLD_REVIEW_SCHEMA
from baywright.db.schema.credit_limit import CREDIT_LIMIT_SCHEMA
from baywright.db.schema.fee import FEE_SCHEMA
from baywright.db.schema.handling import HANDLING_SCHEMA
from baywright.db.schema.invoice_credit import INVOICE_CREDIT_SCHEMA
from baywright.db.schema.invoice_customer import INVOICE_CUSTOMER_SCHEMA
from baywright.db.schema.invoice_dispute import INVOICE_DISPUTE_SCHEMA
from baywright.db.schema.invoice_payment import INVOICE_PAYMENT_SCHEMA
from baywright.db.schema.invoice_reminder import INVOICE_REMINDER_SCHEMA
from baywright.db.schema.invoice_tax import INVOICE_TAX_SCHEMA
from baywright.db.schema.invoice_void import INVOICE_VOID_SCHEMA
from baywright.db.schema.invoice_writeoff import INVOICE_WRITEOFF_SCHEMA
from baywright.db.schema.invoicing import INVOICING_SCHEMA
from baywright.db.schema.item_reorder import ITEM_REORDER_SCHEMA
from baywright.db.schema.late_fee_policy import LATE_FEE_POLICY_SCHEMA
from baywright.db.schema.lot_hold_reason import LOT_HOLD_REASON_SCHEMA
from baywright.db.schema.master_data import MASTER_DATA_SCHEMA
from baywright.db.schema.outbound import OUTBOUND_SCHEMA
from baywright.db.schema.ownership import OWNERSHIP_SCHEMA
from baywright.db.schema.packing import PACKING_SCHEMA
from baywright.db.schema.partner_phone import PARTNER_PHONE_SCHEMA
from baywright.db.schema.payment_terms import PAYMENT_TERMS_SCHEMA
from baywright.db.schema.promise import PROMISE_SCHEMA
from baywright.db.schema.repairs import REPAIRS_SCHEMA
from baywright.db.schema.reversals import REVERSALS_SCHEMA
from baywright.db.schema.stock import STOCK_SCHEMA
from baywright.db.schema.tiers import TIERS_SCHEMA

MIGRATIONS: Final[tuple[Migration, ...]] = (
    CORE_SCHEMA,
    MASTER_DATA_SCHEMA,
    STOCK_SCHEMA,
    OUTBOUND_SCHEMA,
    BILLING_SCHEMA,
    COUNTING_SCHEMA,
    PACKING_SCHEMA,
    HANDLING_SCHEMA,
    INVOICING_SCHEMA,
    TIERS_SCHEMA,
    INVOICE_TAX_SCHEMA,
    INVOICE_PAYMENT_SCHEMA,
    INVOICE_CREDIT_SCHEMA,
    INVOICE_WRITEOFF_SCHEMA,
    INVOICE_VOID_SCHEMA,
    INVOICE_CUSTOMER_SCHEMA,
    INVOICE_DISPUTE_SCHEMA,
    INVOICE_REMINDER_SCHEMA,
    PAYMENT_TERMS_SCHEMA,
    CREDIT_LIMIT_SCHEMA,
    PROMISE_SCHEMA,
    FEE_SCHEMA,
    LATE_FEE_POLICY_SCHEMA,
    CREDIT_HOLD_SCHEMA,
    CREDIT_HOLD_REVIEW_SCHEMA,
    LOT_HOLD_REASON_SCHEMA,
    ITEM_REORDER_SCHEMA,
    PARTNER_PHONE_SCHEMA,
    OWNERSHIP_SCHEMA,
    CORRECTIONS_SCHEMA,
    REVERSALS_SCHEMA,
    REPAIRS_SCHEMA,
)

__all__ = ["MIGRATIONS"]
