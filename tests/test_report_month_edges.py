"""The month reports on a book with nothing in it, and the rows they divide by zero.

Each of these pages divides one number by another: a share by the whole book, an average by the
count of bills, a rate by the units moved. A book can be empty, and a row can carry no units, and
neither may raise: a report that raises on an empty warehouse is a report nobody can run on the day
it would be most useful.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from baywright.money import Money
from baywright.store import (
    bill_customer_month,
    handling_kind_month,
    invoice_volume,
    payment_customer_month,
    rate_realised,
    storage_kind_share,
    tax_rate_mix,
    void_reason,
)
from tests.conftest import Invoke
from tests.test_cli_invoice import price_a_period

TODAY = datetime.now(tz=timezone.utc).date()
YESTERDAY = (TODAY - timedelta(days=1)).isoformat()
TOMORROW = (TODAY + timedelta(days=1)).isoformat()


def test_no_storage_charge_divides_to_nothing(monkeypatch) -> None:
    monkeypatch.setattr(storage_kind_share.locations, "list_locations", lambda *_a, **_k: [])
    monkeypatch.setattr(storage_kind_share.billing, "charges", lambda *_a, **_k: [])
    assert storage_kind_share.by_kind(None) == []


def test_a_storage_charge_on_no_known_place_is_counted_as_unknown(monkeypatch) -> None:
    charge = SimpleNamespace(location_id="LOC-GONE", amount=Money(250))
    monkeypatch.setattr(storage_kind_share.locations, "list_locations", lambda *_a, **_k: [])
    monkeypatch.setattr(storage_kind_share.billing, "charges", lambda *_a, **_k: [charge])
    found = storage_kind_share.by_kind(None)
    assert found[0][0].kind == "unknown"
    assert found[0][0].charges == 1
    assert found[0][1] == 10_000


def test_a_handling_charge_with_no_units_has_no_rate(monkeypatch) -> None:
    charge = SimpleNamespace(
        document_kind=SimpleNamespace(value="receipt"),
        quantity_milli=0,
        amount=Money(0),
    )
    monkeypatch.setattr(rate_realised.handling, "charges", lambda *_a, **_k: [charge])
    found = rate_realised.by_kind(None)
    assert found[0].per_thousand == Money(0)
    assert found[0].documents == 1


def test_a_month_with_no_handling_charge_has_no_rows(monkeypatch) -> None:
    monkeypatch.setattr(handling_kind_month.handling, "charges", lambda *_a, **_k: [])
    assert handling_kind_month.by_month(None) == []
    assert handling_kind_month.months(None) == []


def test_a_customer_month_with_no_bills_has_no_average() -> None:
    row = bill_customer_month.CustomerMonth(
        customer="CUS-1", month="2026-03", bills=0, charged=Money(0)
    )
    assert row.average == Money(0)


def test_a_payment_month_with_no_payments_has_no_average() -> None:
    row = payment_customer_month.CustomerMonth(
        customer="CUS-1", month="2026-03", payments=0, received=Money(0)
    )
    assert row.average == Money(0)


def test_a_payment_against_a_bill_nobody_knows_is_unknown(monkeypatch) -> None:
    payment = SimpleNamespace(
        invoice_id="INV-GONE",
        amount=Money(500),
        paid_at=SimpleNamespace(year=2026, month=3),
    )
    monkeypatch.setattr(payment_customer_month.invoicing, "list_invoices", lambda *_a, **_k: [])
    monkeypatch.setattr(payment_customer_month.payments, "payments", lambda *_a, **_k: [payment])
    found = payment_customer_month.by_customer(None)
    assert found[0].customer == "unknown"
    assert found[0].received == Money(500)


def test_a_void_with_no_reason_is_still_a_reason(monkeypatch) -> None:
    invoice = SimpleNamespace(
        id="INV-1",
        customer_code="CUS-1",
        customer_id="CUS-1",
        voided_at="2026-03-02T09:00:00+00:00",
        void_reason=None,
        total=Money(1200),
        period_end=date(2026, 3, 1),
    )
    monkeypatch.setattr(void_reason.invoicing, "list_invoices", lambda *_a, **_k: [invoice])
    found = void_reason.by_reason(None)
    assert found[0][0].reason == "no reason given"
    assert found[0][0].voided == Money(1200)
    assert found[0][1] == 10_000


def test_a_book_with_no_bill_has_no_void_share(monkeypatch) -> None:
    monkeypatch.setattr(void_reason.invoicing, "list_invoices", lambda *_a, **_k: [])
    assert void_reason.by_reason(None) == []


def test_a_month_with_no_bill_has_no_average() -> None:
    row = invoice_volume.BillMonth(month="2026-03", bills=0, charged=Money(0))
    assert row.average == Money(0)


def test_the_customers_of_the_month_page_come_out_once(monkeypatch) -> None:
    invoice = SimpleNamespace(
        id="INV-1",
        customer_code="CUS-1",
        customer_id="CUS-1",
        voided_at=None,
        subtotal=Money(900),
        period_end=date(2026, 3, 1),
    )
    monkeypatch.setattr(
        bill_customer_month.invoicing, "list_invoices", lambda *_a, **_k: [invoice, invoice]
    )
    assert bill_customer_month.customers(None) == ["CUS-1"]


def test_the_months_of_the_handling_page_come_out_once(monkeypatch) -> None:
    charge = SimpleNamespace(
        document_kind=SimpleNamespace(value="receipt"),
        quantity_milli=1000,
        amount=Money(100),
        period_end=date(2026, 3, 1),
    )
    monkeypatch.setattr(handling_kind_month.handling, "charges", lambda *_a, **_k: [charge, charge])
    assert handling_kind_month.months(None) == ["2026-03"]


def test_a_rent_of_nothing_has_no_share(monkeypatch) -> None:
    charge = SimpleNamespace(location_id="LOC-1", amount=Money(0))
    place = SimpleNamespace(id="LOC-1", kind=SimpleNamespace(value="pick"))
    monkeypatch.setattr(storage_kind_share.locations, "list_locations", lambda *_a, **_k: [place])
    monkeypatch.setattr(storage_kind_share.billing, "charges", lambda *_a, **_k: [charge])
    found = storage_kind_share.by_kind(None)
    assert found[0][1] == 0


def test_a_book_charged_no_tax_has_no_tax_share(monkeypatch) -> None:
    invoice = SimpleNamespace(
        id="INV-1",
        customer_code="CUS-1",
        voided_at=None,
        tax=Money(0),
        subtotal=Money(1000),
        total=Money(1000),
        tax_basis_points=0,
        period_end=date(2026, 3, 1),
    )
    monkeypatch.setattr(tax_rate_mix.invoicing, "list_invoices", lambda *_a, **_k: [invoice])
    found = tax_rate_mix.by_rate(None)
    assert found[0][1] == 0


def test_a_void_share_of_no_bills_is_no_share() -> None:
    assert void_reason._share_of(0, 0) == 0


def test_a_fully_paid_bill_is_not_a_customer_owing(invoke: Invoke) -> None:
    price_a_period(invoke)
    issued = json.loads(
        invoke(
            "--json",
            "invoice",
            "issue",
            "--number",
            "INV-1",
            "--customer",
            "CUS-1",
            "--from",
            YESTERDAY,
            "--to",
            TOMORROW,
        ).stdout
    )
    invoke("invoice", "pay", "INV-1", "--amount", issued["total"])
    result = invoke("report", "last-payment")
    assert result.exit_code == 0
    assert "no customer owes anything" in result.stdout


def test_the_customer_page_of_the_early_payments_says_so_when_empty(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "early-payment", "--by-customer")
    assert result.exit_code == 0
    assert "no payment has arrived before its due day" in result.stdout
