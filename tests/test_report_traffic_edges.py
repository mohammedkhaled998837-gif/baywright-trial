"""
The traffic and share pages on a book with nothing in it, and rows that divide by zero.

Each of these pages divides one number by another: a share by the movements of a month, an
average by the receipts that arrived, a part by the billing of the book. A book can be empty and
a row can carry nothing, and neither may raise: a page that raises on an empty warehouse is a
page nobody can run on the day it would be most useful.
"""

from __future__ import annotations

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import (
    bill_unpaid_month,
    credit_share_month,
    item_move_count,
    location_move_count,
    move_month,
    order_line_count,
    partner_role_count,
    partners,
    place_occupancy,
    receipt_line_count,
    supplier_lines,
)


def test_a_month_billed_nothing_has_no_credit_share() -> None:
    row = credit_share_month.CreditShareMonth(month="2026-03", billed=Money(0), credited=Money(0))
    assert row.share_basis_points == 0


def test_a_month_with_no_receipt_has_no_average_lines() -> None:
    assert receipt_line_count.ReceiptLines(month="2026-03", receipts=0, lines=0).average_lines == 0


def test_a_month_with_no_order_has_no_average_lines() -> None:
    assert order_line_count.OrderLines(month="2026-03", orders=0, lines=0).average_lines == 0


def test_no_move_is_no_share_of_them(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(move_month, "MAX_ROWS", 500)
    assert move_month._share_of(0, 0) == 0
    assert item_move_count._share_of(0, 0) == 0
    assert location_move_count._share_of(0, 0) == 0


def test_no_receipt_is_no_average_from_a_supplier() -> None:
    assert supplier_lines.SupplierLines(supplier="SUP-1", receipts=0, lines=0).average_lines == 0


def test_a_warehouse_with_no_place_has_no_occupancy() -> None:
    assert place_occupancy.Occupancy(places=0, in_use=0).share_basis_points == 0


def test_a_month_billed_nothing_has_no_unpaid_share() -> None:
    row = bill_unpaid_month.UnpaidMonth(month="2026-03", billed=Money(0), paid=Money(0))
    assert row.share_basis_points == 0
    assert row.unpaid == Money(0)


def test_a_month_paid_more_than_it_billed_has_no_unpaid_share() -> None:
    row = bill_unpaid_month.UnpaidMonth(month="2026-03", billed=Money(100), paid=Money(150))
    assert row.share_basis_points == 0
    assert row.unpaid == Money(-50)


def test_no_partner_is_no_share_of_the_roles(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(partners, "list_partners", lambda *_a, **_k: [])
    assert partner_role_count.by_role(transaction) == []
    assert partner_role_count._share_of(0, 0) == 0
