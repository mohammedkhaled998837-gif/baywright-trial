"""Every command the CLI exposes, in help order."""

from __future__ import annotations

from typing import Final

import click

from baywright.cli.commands import (
    document_history,  # noqa: F401 - registers its commands
    document_partner,  # noqa: F401 - registers its commands
    invoice_fee,  # noqa: F401 - registers its commands
    invoice_import,  # noqa: F401 - registers its commands
    invoice_letter,  # noqa: F401 - registers its commands
    invoice_money,  # noqa: F401 - registers its commands
    invoice_trace,  # noqa: F401 - registers its commands
    item_case_size,  # noqa: F401 - registers its commands
    item_shelf_life,  # noqa: F401 - registers its commands
    item_trace,  # noqa: F401 - registers its commands
    item_weight,  # noqa: F401 - registers its commands
    location_ledger,  # noqa: F401 - registers its commands
    location_mixing,  # noqa: F401 - registers its commands
    lot_extend,  # noqa: F401 - registers its commands
    lot_identity,  # noqa: F401 - registers its commands
    lot_placement,  # noqa: F401 - registers its commands
    lot_show,  # noqa: F401 - registers its commands
    lot_supplier,  # noqa: F401 - registers its commands
    lot_trace,  # noqa: F401 - registers its commands
    order_copy,  # noqa: F401 - registers its commands
    order_note,  # noqa: F401 - registers its commands
    order_pickable,  # noqa: F401 - registers its commands
    order_requested,  # noqa: F401 - registers its commands
    order_trace,  # noqa: F401 - registers its commands
    partner_email,  # noqa: F401 - registers its commands
    partner_import,  # noqa: F401 - registers its commands
    partner_phone,  # noqa: F401 - registers its commands
    receipt_copy,  # noqa: F401 - registers its commands
    receipt_expected,  # noqa: F401 - registers its commands
    receipt_note,  # noqa: F401 - registers its commands
    receipt_trace,  # noqa: F401 - registers its commands
    report_adjustments,  # noqa: F401 - registers its commands
    report_aging,  # noqa: F401 - registers its commands
    report_allowances,  # noqa: F401 - registers its commands
    report_ar,  # noqa: F401 - registers its commands
    report_audit_summary,  # noqa: F401 - registers its commands
    report_basket,  # noqa: F401 - registers its commands
    report_bill_check,  # noqa: F401 - registers its commands
    report_bill_customer_month,  # noqa: F401 - registers its commands
    report_bill_days_month,  # noqa: F401 - registers its commands
    report_bill_due_gap,  # noqa: F401 - registers its commands
    report_bill_line_share,  # noqa: F401 - registers its commands
    report_bill_lines,  # noqa: F401 - registers its commands
    report_bill_month_open,  # noqa: F401 - registers its commands
    report_bill_unpaid_month,  # noqa: F401 - registers its commands
    report_billing_cadence,  # noqa: F401 - registers its commands
    report_billing_lead,  # noqa: F401 - registers its commands
    report_bills_no_customer,  # noqa: F401 - registers its commands
    report_bills_no_lines,  # noqa: F401 - registers its commands
    report_bills_one_line,  # noqa: F401 - registers its commands
    report_blocked_items_ordered,  # noqa: F401 - registers its commands
    report_blocked_stock,  # noqa: F401 - registers its commands
    report_brief,  # noqa: F401 - registers its commands
    report_calls,  # noqa: F401 - registers its commands
    report_cancel_share,  # noqa: F401 - registers its commands
    report_capacity,  # noqa: F401 - registers its commands
    report_cash_days,  # noqa: F401 - registers its commands
    report_cashflow,  # noqa: F401 - registers its commands
    report_change_volume,  # noqa: F401 - registers its commands
    report_charge_mix,  # noqa: F401 - registers its commands
    report_chase_aging,  # noqa: F401 - registers its commands
    report_chase_by_place,  # noqa: F401 - registers its commands
    report_chase_list,  # noqa: F401 - registers its commands
    report_collect,  # noqa: F401 - registers its commands
    report_concentration,  # noqa: F401 - registers its commands
    report_corrected_drafts,  # noqa: F401 - registers its commands
    report_correction_churn,  # noqa: F401 - registers its commands
    report_count_accuracy,  # noqa: F401 - registers its commands
    report_count_post_lag,  # noqa: F401 - registers its commands
    report_cover,  # noqa: F401 - registers its commands
    report_credit,  # noqa: F401 - registers its commands
    report_credit_bill_share,  # noqa: F401 - registers its commands
    report_credit_calls,  # noqa: F401 - registers its commands
    report_credit_hold_aging,  # noqa: F401 - registers its commands
    report_credit_lag,  # noqa: F401 - registers its commands
    report_credit_mix,  # noqa: F401 - registers its commands
    report_credit_month,  # noqa: F401 - registers its commands
    report_credit_on_void,  # noqa: F401 - registers its commands
    report_credit_over_bill,  # noqa: F401 - registers its commands
    report_credit_rate,  # noqa: F401 - registers its commands
    report_credit_reason,  # noqa: F401 - registers its commands
    report_credit_repeat_bills,  # noqa: F401 - registers its commands
    report_credit_share_month,  # noqa: F401 - registers its commands
    report_credit_size,  # noqa: F401 - registers its commands
    report_credit_use,  # noqa: F401 - registers its commands
    report_customer_base,  # noqa: F401 - registers its commands
    report_customer_bill_count,  # noqa: F401 - registers its commands
    report_customer_credit_share,  # noqa: F401 - registers its commands
    report_customer_dispute_share,  # noqa: F401 - registers its commands
    report_customer_first,  # noqa: F401 - registers its commands
    report_customer_last_credit,  # noqa: F401 - registers its commands
    report_customer_net_billing,  # noqa: F401 - registers its commands
    report_customer_paid_share,  # noqa: F401 - registers its commands
    report_customer_tax_share,  # noqa: F401 - registers its commands
    report_customer_void_share,  # noqa: F401 - registers its commands
    report_customer_yield,  # noqa: F401 - registers its commands
    report_customers_one_item,  # noqa: F401 - registers its commands
    report_cycle,  # noqa: F401 - registers its commands
    report_dispute_money,  # noqa: F401 - registers its commands
    report_dispute_month,  # noqa: F401 - registers its commands
    report_dispute_rate,  # noqa: F401 - registers its commands
    report_dispute_reason,  # noqa: F401 - registers its commands
    report_disputed_bills,  # noqa: F401 - registers its commands
    report_disputes,  # noqa: F401 - registers its commands
    report_dormant,  # noqa: F401 - registers its commands
    report_double_billed,  # noqa: F401 - registers its commands
    report_draft_counts,  # noqa: F401 - registers its commands
    report_draft_orders,  # noqa: F401 - registers its commands
    report_draft_receipts,  # noqa: F401 - registers its commands
    report_due_week,  # noqa: F401 - registers its commands
    report_duplicate_payments,  # noqa: F401 - registers its commands
    report_early_payment,  # noqa: F401 - registers its commands
    report_expected_load,  # noqa: F401 - registers its commands
    report_expiry_by_item,  # noqa: F401 - registers its commands
    report_expiry_by_place,  # noqa: F401 - registers its commands
    report_expiry_by_supplier,  # noqa: F401 - registers its commands
    report_expiry_month,  # noqa: F401 - registers its commands
    report_expiry_soon,  # noqa: F401 - registers its commands
    report_fee_lag,  # noqa: F401 - registers its commands
    report_fee_mix,  # noqa: F401 - registers its commands
    report_fee_month,  # noqa: F401 - registers its commands
    report_fees,  # noqa: F401 - registers its commands
    report_finance,  # noqa: F401 - registers its commands
    report_gate_list,  # noqa: F401 - registers its commands
    report_handling_doc_share,  # noqa: F401 - registers its commands
    report_handling_kind_month,  # noqa: F401 - registers its commands
    report_handling_share,  # noqa: F401 - registers its commands
    report_held_partners_ordered,  # noqa: F401 - registers its commands
    report_hold_by_item,  # noqa: F401 - registers its commands
    report_hold_by_place,  # noqa: F401 - registers its commands
    report_hold_share,  # noqa: F401 - registers its commands
    report_holds,  # noqa: F401 - registers its commands
    report_idle_partners,  # noqa: F401 - registers its commands
    report_invoice_gaps,  # noqa: F401 - registers its commands
    report_invoice_size,  # noqa: F401 - registers its commands
    report_invoice_volume,  # noqa: F401 - registers its commands
    report_item_move_count,  # noqa: F401 - registers its commands
    report_item_pickable,  # noqa: F401 - registers its commands
    report_item_putaway_gaps,  # noqa: F401 - registers its commands
    report_item_spread,  # noqa: F401 - registers its commands
    report_item_spread_count,  # noqa: F401 - registers its commands
    report_item_suppliers,  # noqa: F401 - registers its commands
    report_item_yield,  # noqa: F401 - registers its commands
    report_items_blocked_with_lots,  # noqa: F401 - registers its commands
    report_items_case_of_one,  # noqa: F401 - registers its commands
    report_items_duplicate_names,  # noqa: F401 - registers its commands
    report_items_never_received,  # noqa: F401 - registers its commands
    report_items_never_sold,  # noqa: F401 - registers its commands
    report_items_no_case_size,  # noqa: F401 - registers its commands
    report_items_no_reorder,  # noqa: F401 - registers its commands
    report_items_no_shelf_life,  # noqa: F401 - registers its commands
    report_items_no_weight,  # noqa: F401 - registers its commands
    report_items_sku_lookalikes,  # noqa: F401 - registers its commands
    report_items_zero_shelf_life,  # noqa: F401 - registers its commands
    report_last_bill,  # noqa: F401 - registers its commands
    report_last_payment,  # noqa: F401 - registers its commands
    report_late_fee_gap,  # noqa: F401 - registers its commands
    report_line_density,  # noqa: F401 - registers its commands
    report_line_value,  # noqa: F401 - registers its commands
    report_location_item_count,  # noqa: F401 - registers its commands
    report_location_mix,  # noqa: F401 - registers its commands
    report_location_move_count,  # noqa: F401 - registers its commands
    report_location_unit_share,  # noqa: F401 - registers its commands
    report_location_yield,  # noqa: F401 - registers its commands
    report_locations_empty,  # noqa: F401 - registers its commands
    report_locations_overfilled,  # noqa: F401 - registers its commands
    report_lot_age,  # noqa: F401 - registers its commands
    report_lot_code_collisions,  # noqa: F401 - registers its commands
    report_lot_fragmentation,  # noqa: F401 - registers its commands
    report_lot_hold_aging,  # noqa: F401 - registers its commands
    report_lot_hold_reasons,  # noqa: F401 - registers its commands
    report_lots_available_expired,  # noqa: F401 - registers its commands
    report_lots_held_with_stock,  # noqa: F401 - registers its commands
    report_lots_no_expiry,  # noqa: F401 - registers its commands
    report_lots_no_supplier,  # noqa: F401 - registers its commands
    report_lots_rejected_with_stock,  # noqa: F401 - registers its commands
    report_mixed_locations,  # noqa: F401 - registers its commands
    report_move_month,  # noqa: F401 - registers its commands
    report_negative_stock,  # noqa: F401 - registers its commands
    report_open_bills,  # noqa: F401 - registers its commands
    report_open_days,  # noqa: F401 - registers its commands
    report_order_customer_share,  # noqa: F401 - registers its commands
    report_order_frequency,  # noqa: F401 - registers its commands
    report_order_kind_count,  # noqa: F401 - registers its commands
    report_order_lead,  # noqa: F401 - registers its commands
    report_order_line_count,  # noqa: F401 - registers its commands
    report_order_month,  # noqa: F401 - registers its commands
    report_order_status_share,  # noqa: F401 - registers its commands
    report_orders_due_week,  # noqa: F401 - registers its commands
    report_orders_no_lines,  # noqa: F401 - registers its commands
    report_orders_no_requested,  # noqa: F401 - registers its commands
    report_orders_same_customer_open,  # noqa: F401 - registers its commands
    report_orders_stuck_picked,  # noqa: F401 - registers its commands
    report_overdue,  # noqa: F401 - registers its commands
    report_overpaid_bills,  # noqa: F401 - registers its commands
    report_pack_lag,  # noqa: F401 - registers its commands
    report_paid_month,  # noqa: F401 - registers its commands
    report_partner_role_count,  # noqa: F401 - registers its commands
    report_partners_both_roles,  # noqa: F401 - registers its commands
    report_partners_carrier_supplier,  # noqa: F401 - registers its commands
    report_partners_credit_zero,  # noqa: F401 - registers its commands
    report_partners_duplicate_names,  # noqa: F401 - registers its commands
    report_partners_email_duplicate,  # noqa: F401 - registers its commands
    report_partners_email_invalid,  # noqa: F401 - registers its commands
    report_partners_hold_no_review,  # noqa: F401 - registers its commands
    report_partners_no_credit_limit,  # noqa: F401 - registers its commands
    report_partners_no_email,  # noqa: F401 - registers its commands
    report_partners_no_phone,  # noqa: F401 - registers its commands
    report_partners_no_terms,  # noqa: F401 - registers its commands
    report_partners_odd_terms,  # noqa: F401 - registers its commands
    report_partners_zero_limit_ordered,  # noqa: F401 - registers its commands
    report_partners_zero_terms,  # noqa: F401 - registers its commands
    report_payment_customer_month,  # noqa: F401 - registers its commands
    report_payment_day,  # noqa: F401 - registers its commands
    report_payment_late,  # noqa: F401 - registers its commands
    report_payment_no_reference,  # noqa: F401 - registers its commands
    report_payment_pace,  # noqa: F401 - registers its commands
    report_payment_reference,  # noqa: F401 - registers its commands
    report_payment_size,  # noqa: F401 - registers its commands
    report_period_length,  # noqa: F401 - registers its commands
    report_phone_coverage,  # noqa: F401 - registers its commands
    report_pick_lag,  # noqa: F401 - registers its commands
    report_pick_short,  # noqa: F401 - registers its commands
    report_place_age,  # noqa: F401 - registers its commands
    report_place_occupancy,  # noqa: F401 - registers its commands
    report_place_supplier_share,  # noqa: F401 - registers its commands
    report_plans,  # noqa: F401 - registers its commands
    report_promise,  # noqa: F401 - registers its commands
    report_promise_slips,  # noqa: F401 - registers its commands
    report_putaway_lag,  # noqa: F401 - registers its commands
    report_putaway_worklist,  # noqa: F401 - registers its commands
    report_quarantine,  # noqa: F401 - registers its commands
    report_rate_drift,  # noqa: F401 - registers its commands
    report_rate_history,  # noqa: F401 - registers its commands
    report_rate_realised,  # noqa: F401 - registers its commands
    report_receipt_cancel_share,  # noqa: F401 - registers its commands
    report_receipt_expected_late,  # noqa: F401 - registers its commands
    report_receipt_gaps,  # noqa: F401 - registers its commands
    report_receipt_gaps_by_item,  # noqa: F401 - registers its commands
    report_receipt_gaps_by_supplier,  # noqa: F401 - registers its commands
    report_receipt_kind_count,  # noqa: F401 - registers its commands
    report_receipt_lead,  # noqa: F401 - registers its commands
    report_receipt_line_count,  # noqa: F401 - registers its commands
    report_receipt_line_gaps,  # noqa: F401 - registers its commands
    report_receipt_month,  # noqa: F401 - registers its commands
    report_receipt_post_lag,  # noqa: F401 - registers its commands
    report_receipt_supplier_share,  # noqa: F401 - registers its commands
    report_receipt_wait,  # noqa: F401 - registers its commands
    report_receipts_expected_past,  # noqa: F401 - registers its commands
    report_receipts_expected_today,  # noqa: F401 - registers its commands
    report_receipts_no_expected,  # noqa: F401 - registers its commands
    report_receipts_no_lines,  # noqa: F401 - registers its commands
    report_receipts_one_line,  # noqa: F401 - registers its commands
    report_reject_share,  # noqa: F401 - registers its commands
    report_reorder,  # noqa: F401 - registers its commands
    report_replenish,  # noqa: F401 - registers its commands
    report_scorecard,  # noqa: F401 - registers its commands
    report_settings_gaps,  # noqa: F401 - registers its commands
    report_ship_lag,  # noqa: F401 - registers its commands
    report_shrinkage,  # noqa: F401 - registers its commands
    report_slow_items,  # noqa: F401 - registers its commands
    report_split_payments,  # noqa: F401 - registers its commands
    report_still_items,  # noqa: F401 - registers its commands
    report_stock_age,  # noqa: F401 - registers its commands
    report_stock_in_quarantine,  # noqa: F401 - registers its commands
    report_stock_in_staging,  # noqa: F401 - registers its commands
    report_stock_no_lot,  # noqa: F401 - registers its commands
    report_stock_share,  # noqa: F401 - registers its commands
    report_stock_single_unit,  # noqa: F401 - registers its commands
    report_stock_turn,  # noqa: F401 - registers its commands
    report_storage_days,  # noqa: F401 - registers its commands
    report_storage_hold,  # noqa: F401 - registers its commands
    report_storage_kind_share,  # noqa: F401 - registers its commands
    report_supplier_drip,  # noqa: F401 - registers its commands
    report_supplier_gaps,  # noqa: F401 - registers its commands
    report_supplier_lines,  # noqa: F401 - registers its commands
    report_supplier_share,  # noqa: F401 - registers its commands
    report_supplier_yield,  # noqa: F401 - registers its commands
    report_suppliers_never_used,  # noqa: F401 - registers its commands
    report_suppliers_one_item,  # noqa: F401 - registers its commands
    report_tax_customer,  # noqa: F401 - registers its commands
    report_tax_month,  # noqa: F401 - registers its commands
    report_tax_rate_bills,  # noqa: F401 - registers its commands
    report_tax_rate_mix,  # noqa: F401 - registers its commands
    report_tax_rate_month,  # noqa: F401 - registers its commands
    report_tax_zero_bills,  # noqa: F401 - registers its commands
    report_terms_gap,  # noqa: F401 - registers its commands
    report_terms_money,  # noqa: F401 - registers its commands
    report_transfer_log,  # noqa: F401 - registers its commands
    report_transfer_pairs,  # noqa: F401 - registers its commands
    report_unbilled,  # noqa: F401 - registers its commands
    report_unbilled_age,  # noqa: F401 - registers its commands
    report_unplaced,  # noqa: F401 - registers its commands
    report_unpriced_receipts,  # noqa: F401 - registers its commands
    report_void_month,  # noqa: F401 - registers its commands
    report_void_rate,  # noqa: F401 - registers its commands
    report_void_reason,  # noqa: F401 - registers its commands
    report_volume,  # noqa: F401 - registers its commands
    report_work,  # noqa: F401 - registers its commands
    report_write_off_items,  # noqa: F401 - registers its commands
    report_write_off_log,  # noqa: F401 - registers its commands
    report_write_off_places,  # noqa: F401 - registers its commands
    report_write_off_reasons,  # noqa: F401 - registers its commands
    report_writeoff_lag,  # noqa: F401 - registers its commands
    report_writeoff_rate,  # noqa: F401 - registers its commands
    report_zero_bills,  # noqa: F401 - registers its commands
    report_zero_stock,  # noqa: F401 - registers its commands
    stock_expiry,  # noqa: F401 - registers its commands
    stock_move,  # noqa: F401 - registers its commands
    stock_places,  # noqa: F401 - registers its commands
    stock_replenish,  # noqa: F401 - registers its commands
    stock_write_off,  # noqa: F401 - registers its commands
)
from baywright.cli.commands.allocate import allocate_command
from baywright.cli.commands.backup import (
    backup_command,
    backup_verify_command,
    restore_command,
)
from baywright.cli.commands.billing import billing_group
from baywright.cli.commands.count import count_group
from baywright.cli.commands.data import export_command, import_command
from baywright.cli.commands.expiry import expiry_group
from baywright.cli.commands.handling import handling_group
from baywright.cli.commands.health import health_command
from baywright.cli.commands.init import init_command
from baywright.cli.commands.invoice import invoice_group
from baywright.cli.commands.lots import lot_group
from baywright.cli.commands.master_data import item_group, location_group
from baywright.cli.commands.metrics import metrics_group
from baywright.cli.commands.migrate import migrate_command
from baywright.cli.commands.movements import putaway_group, stock_group
from baywright.cli.commands.orders import order_group
from baywright.cli.commands.pack import pack_command
from baywright.cli.commands.partners import partner_group
from baywright.cli.commands.pick import pick_command
from baywright.cli.commands.receipts import receipt_group
from baywright.cli.commands.report import report_group
from baywright.cli.commands.ship import ship_command
from baywright.cli.commands.statement import statement_command
from baywright.cli.commands.wave import wave_group

COMMANDS: Final[tuple[click.Command, ...]] = (
    init_command,
    backup_command,
    backup_verify_command,
    restore_command,
    migrate_command,
    health_command,
    item_group,
    location_group,
    metrics_group,
    partner_group,
    lot_group,
    receipt_group,
    stock_group,
    putaway_group,
    order_group,
    count_group,
    expiry_group,
    allocate_command,
    pick_command,
    pack_command,
    ship_command,
    wave_group,
    billing_group,
    handling_group,
    invoice_group,
    statement_command,
    report_group,
    export_command,
    import_command,
)

__all__ = ["COMMANDS"]
