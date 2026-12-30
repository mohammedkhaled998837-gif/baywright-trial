"""The share and month pages on a book with nothing in it, and the rows that divide by zero.

Each of these pages divides one number by another: a share by the money of the whole book, an
average by the bills of a month, a count by the bills issued. A book can be empty and a row can
carry no bills, and neither may raise: a page that raises on an empty warehouse is a page nobody
can run on the day it would be most useful.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from baywright.db.connection import Transaction
from baywright.money import Money
from baywright.store import (
    customer_bill_count,
    customer_credit_share,
    customer_dispute_share,
    customer_paid_share,
    customer_tax_share,
    customer_void_share,
    invoicing,
    items,
    order_month,
    payments,
    receipt_month,
    receiving,
    stock,
    stock_share,
    tax_zero_bills,
)


def test_a_month_with_no_order_has_no_share() -> None:
    row = order_month.OrderMonth(month="2026-03", orders=0, top_status="open", top_count=0)
    assert row.top_share_basis_points == 0


def test_a_month_with_no_receipt_has_no_share() -> None:
    assert (
        receipt_month.ReceiptMonth(month="2026-03", receipts=0, posted=0).posted_share_basis_points
        == 0
    )


def test_no_receipt_means_no_worst_month(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(receiving, "list_receipts", lambda *_a, **_k: [])
    assert receipt_month.worst(transaction) is None


def test_a_customer_billed_nothing_has_no_credit_share() -> None:
    row = customer_credit_share.CustomerCredits(
        customer="CUS-1", billed=Money(0), credited=Money(0)
    )
    assert row.share_basis_points == 0


def test_a_customer_with_no_bill_has_no_void_share() -> None:
    row = customer_void_share.CustomerVoids(customer="CUS-1", issued=0, voided=0, lost=Money(0))
    assert row.share_basis_points == 0


def test_a_customer_with_no_bill_has_no_dispute_share() -> None:
    row = customer_dispute_share.CustomerDisputes(
        customer="CUS-1", issued=0, disputed=0, held=Money(0)
    )
    assert row.share_basis_points == 0


def test_a_customer_with_no_bill_has_no_average_bill() -> None:
    row = customer_bill_count.CustomerBills(customer="CUS-1", bills=0, charged=Money(0))
    assert row.average == Money(0)


def test_no_cash_is_no_share_of_it() -> None:
    assert customer_paid_share._share_of(0, 0) == 0


def test_no_tax_is_no_share_of_it() -> None:
    assert customer_tax_share._share_of(0, 0) == 0


def test_no_units_is_no_share_of_them() -> None:
    assert stock_share._share_of(0, 0) == 0


def test_a_payment_against_a_bill_nobody_knows_is_not_cash(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    payment = SimpleNamespace(invoice_id="INV-GONE", amount=Money(500))
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    monkeypatch.setattr(payments, "payments", lambda *_a, **_k: [payment])
    assert customer_paid_share.by_customer(transaction) == []


def test_an_empty_shelf_has_no_item_share(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(items, "skus_by_id", lambda *_a, **_k: {})
    monkeypatch.setattr(stock, "by_location", lambda *_a, **_k: {})
    assert stock_share.by_item(transaction) == []


def test_no_bill_at_no_tax_is_no_money(
    monkeypatch: pytest.MonkeyPatch, transaction: Transaction
) -> None:
    monkeypatch.setattr(invoicing, "list_invoices", lambda *_a, **_k: [])
    assert tax_zero_bills.money(transaction) == Money(0)
