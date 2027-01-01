"""The columns each table may be written with, and the ones a caller may change.

The generic persistence helpers build a table name and a column list into a
statement, so both have to come from a closed list rather than from a caller. The
lists live here on their own: they are long, they change whenever the schema does,
and a reader looking for "may this column be written" should not have to scroll
past the row helpers to find the answer.
"""

from __future__ import annotations

from typing import Final

# Only these tables, with exactly these columns, may be written through the
# generic helpers. The sets are closed on purpose: a caller cannot pass an
# arbitrary identifier or an unexpected column into a statement.
TABLE_COLUMNS: Final[dict[str, frozenset[str]]] = {
    "item": frozenset(
        {
            "id",
            "sku",
            "name",
            "uom",
            "handling_class",
            "storage_requirement",
            "weight_grams",
            "units_per_case",
            "shelf_life_days",
            "status",
            "created_at",
            "updated_at",
        }
    ),
    "location": frozenset(
        {
            "id",
            "code",
            "kind",
            "aisle",
            "bay",
            "level",
            "capacity_milli",
            "max_lots",
            "allow_mixed_items",
            "allow_mixed_lots",
            "storage_requirement",
            "status",
            "created_at",
            "updated_at",
        }
    ),
    "partner": frozenset(
        {"id", "code", "name", "roles", "email", "phone", "status", "created_at", "updated_at"}
    ),
    "lot": frozenset(
        {
            "id",
            "code",
            "item_id",
            "supplier_id",
            "received_at",
            "expires_at",
            "status",
            "created_at",
            "updated_at",
        }
    ),
    "receipt": frozenset(
        {
            "customer_id",
            "id",
            "number",
            "supplier_id",
            "status",
            "expected_at",
            "posted_at",
            "note",
            "created_at",
            "updated_at",
        }
    ),
    "receipt_line": frozenset(
        {
            "id",
            "receipt_id",
            "line_no",
            "item_id",
            "lot_code",
            "expires_at",
            "quantity_milli",
            "created_at",
            "updated_at",
        }
    ),
    "outbound_order": frozenset(
        {
            "id",
            "number",
            "customer_id",
            "status",
            "requested_at",
            "note",
            "created_at",
            "updated_at",
        }
    ),
    "order_line": frozenset(
        {
            "id",
            "order_id",
            "line_no",
            "item_id",
            "quantity_milli",
            "created_at",
            "updated_at",
        }
    ),
    "storage_rate_tier": frozenset(
        {
            "id",
            "rate_id",
            "up_to_milli",
            "cents_per_unit_day",
            "created_at",
            "updated_at",
        }
    ),
    "invoice": frozenset(
        {
            "id",
            "number",
            "period_start",
            "period_end",
            "currency",
            "subtotal_cents",
            "tax_basis_points",
            "tax_cents",
            "total_cents",
            "issued_at",
            "customer_id",
            "due_on",
            "created_at",
            "updated_at",
        }
    ),
    "application_cancel": frozenset(
        {"id", "application_id", "occurred_at", "reason", "created_at", "updated_at"}
    ),
    "debt_restoration": frozenset(
        {
            "id",
            "writeoff_id",
            "payment_id",
            "amount_cents",
            "occurred_at",
            "reason",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_action": frozenset(
        {
            "id",
            "invoice_id",
            "kind",
            "amount_cents",
            "tax_cents",
            "reason",
            "occurred_at",
            "payment_id",
            "refund_id",
            "target_id",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_payment": frozenset(
        {
            "id",
            "invoice_id",
            "amount_cents",
            "currency",
            "reference",
            "paid_at",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_credit": frozenset(
        {
            "id",
            "invoice_id",
            "amount_cents",
            "currency",
            "reason",
            "credited_at",
            "tax_cents",
            "includes_tax",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_fee": frozenset(
        {
            "id",
            "invoice_id",
            "amount_cents",
            "currency",
            "reason",
            "charged_on",
            "taxable",
            "tax_cents",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_promise": frozenset(
        {
            "id",
            "invoice_id",
            "promised_on",
            "noted_at",
            "note",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_reminder": frozenset(
        {
            "id",
            "invoice_id",
            "sent_at",
            "note",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_writeoff": frozenset(
        {
            "id",
            "invoice_id",
            "amount_cents",
            "currency",
            "reason",
            "written_off_at",
            "created_at",
            "updated_at",
        }
    ),
    "invoice_line": frozenset(
        {
            "id",
            "invoice_id",
            "source",
            "source_id",
            "amount_cents",
            "created_at",
            "updated_at",
        }
    ),
    "handling_rate": frozenset(
        {
            "id",
            "document_kind",
            "cents_per_unit",
            "currency",
            "effective_from",
            "status",
            "created_at",
            "updated_at",
        }
    ),
    "handling_charge": frozenset(
        {
            "id",
            "rate_parts",
            "period_start",
            "period_end",
            "document_kind",
            "reference_id",
            "quantity_milli",
            "cents_per_unit",
            "currency",
            "amount_cents",
            "created_at",
            "updated_at",
        }
    ),
    "pack_confirmation": frozenset(
        {
            "id",
            "order_id",
            "quantity_milli",
            "packed_at",
            "created_at",
            "updated_at",
        }
    ),
    "cycle_count": frozenset(
        {
            "id",
            "number",
            "location_id",
            "status",
            "posted_at",
            "note",
            "created_at",
            "updated_at",
        }
    ),
    "cycle_count_line": frozenset(
        {
            "id",
            "count_id",
            "line_no",
            "item_id",
            "lot_id",
            "owner_id",
            "expected_milli",
            "counted_milli",
            "created_at",
            "updated_at",
        }
    ),
    "storage_rate": frozenset(
        {
            "id",
            "location_kind",
            "cents_per_unit_day",
            "currency",
            "effective_from",
            "status",
            "created_at",
            "updated_at",
        }
    ),
    "storage_charge": frozenset(
        {
            "owner_id",
            "id",
            "period_start",
            "period_end",
            "days",
            "location_id",
            "item_id",
            "lot_id",
            "quantity_days_milli",
            "segment_start",
            "segment_end",
            "rate_id",
            "cents_per_unit_day",
            "currency",
            "amount_cents",
            "created_at",
            "updated_at",
        }
    ),
    "stock_move": frozenset(
        {
            "owner_id",
            "id",
            "occurred_at",
            "kind",
            "item_id",
            "lot_id",
            "location_id",
            "quantity_milli",
            "reference_type",
            "reference_id",
            "note",
            "created_at",
            "updated_at",
        }
    ),
}

UNIQUE_COLUMNS: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("item", "sku"),
        ("location", "code"),
        ("partner", "code"),
        ("warehouse", "code"),
        ("receipt", "number"),
        ("outbound_order", "number"),
        ("cycle_count", "number"),
        ("invoice", "number"),
    }
)

MUTABLE_COLUMNS: Final[dict[str, frozenset[str]]] = {
    "cycle_count": frozenset({"status", "posted_at", "note"}),
    "cycle_count_line": frozenset({"counted_milli"}),
    "outbound_order": frozenset({"status", "requested_at", "note", "customer_id"}),
    "order_line": frozenset({"quantity_milli"}),
    "receipt": frozenset({"status", "posted_at", "note", "expected_at", "supplier_id"}),
    "receipt_line": frozenset({"quantity_milli", "lot_code", "expires_at"}),
    "item": frozenset(
        {
            "name",
            "status",
            "reorder_point_milli",
            "weight_grams",
            "units_per_case",
            "shelf_life_days",
        }
    ),
    "location": frozenset({"capacity_milli", "max_lots", "status", "allow_mixed_items"}),
    "partner": frozenset(
        {
            "name",
            "roles",
            "email",
            "phone",
            "status",
            "payment_terms_days",
            "credit_limit_cents",
            "late_fee_basis_points",
            "late_fee_grace_days",
            "credit_hold_at",
            "credit_hold_reason",
            "credit_hold_review_on",
        }
    ),
    "lot": frozenset(
        {"status", "expires_at", "hold_at", "hold_reason", "supplier_id", "code", "received_at"}
    ),
    "invoice": frozenset({"voided_at", "void_reason", "disputed_at", "dispute_reason"}),
}
