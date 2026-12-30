"""The lead and share pages on a book with nothing in it, and the rows that divide by zero.

Each of these pages divides one number by another: a share by the orders of a month, an average by
the receipts that were posted, a part by the whole book. A book can be empty and a row can carry no
bills, and neither may raise: a page that raises on an empty warehouse is a page nobody can run on
the day it would be most useful.
"""

from __future__ import annotations

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import (
    bill_days_month,
    credit_notes,
    customer_last_credit,
    customer_net_billing,
    disputed_bills,
    handling_doc_share,
    invoicing,
    location_unit_share,
    locations,
    order_lead,
    order_status_share,
    orders,
    receipt_supplier_share,
    receipt_wait,
    receiving,
    stock,
)


def test_no_order_asked_for_a_day_is_no_band(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(orders, "list_orders", lambda *_a, **_k: [])
    assert order_lead.bands(transaction) == []
    assert order_lead.short_notice(transaction) == 0


def test_no_notice_is_no_share_of_it() -> None:
    assert order_lead._share_of(0, 0) == 0


def test_a_month_with_no_posted_receipt_has_no_average() -> None:
    row = receipt_wait.WaitMonth(month="2026-03", posted=0, waiting=2, total_days=0, longest=0)
    assert row.average_days == 0


def test_no_posted_receipt_means_no_worst_month(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(receiving, "list_receipts", lambda *_a, **_k: [])
    assert receipt_wait.worst(transaction) is None


def test_a_month_with_no_bill_has_no_days_per_bill() -> None:
    row = bill_days_month.DaysMonth(month="2026-03", bills=0, days=0, charged=Money(0))
    assert row.average_days == 0
    assert row.per_day == Money(0)


def test_a_book_worth_nothing_has_no_share() -> None:
    assert customer_net_billing._share_of(0, 0) == 0


def test_no_units_is_no_share_of_the_places(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(stock, "by_location", lambda *_a, **_k: {})
    monkeypatch.setattr(locations, "list_locations", lambda *_a, **_k: [])
    assert location_unit_share.by_location(transaction) == []
    assert location_unit_share._share_of(0, 0) == 0


def test_no_units_is_no_share_of_the_kinds() -> None:
    assert handling_doc_share._share_of(0, 0) == 0


def test_no_order_is_no_share_of_the_book() -> None:
    assert order_status_share._share_of(0, 0) == 0


def test_no_bill_means_no_customer_without_a_credit(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    monkeypatch.setattr(credit_notes, "credit_notes", lambda *_a, **_k: [])
    assert customer_last_credit.by_customer(transaction) == []


def test_no_truck_is_no_share_of_them() -> None:
    assert receipt_supplier_share._share_of(0, 0) == 0


def test_no_bill_is_no_money_held_back(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    assert disputed_bills.money(transaction) == Money(0)
