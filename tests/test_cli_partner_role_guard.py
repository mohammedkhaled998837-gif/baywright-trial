"""One role rule, every entry point: a document refuses the wrong side of the ledger."""

from __future__ import annotations

from tests.conftest import Invoke, seed_open_order


def test_a_receipt_from_a_customer_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("receipt", "add", "--number", "DN-9", "--supplier", "CUS-1")
    assert result.exit_code != 0
    assert "that partner is not a supplier" in result.stderr


def test_an_order_for_a_supplier_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "add", "--number", "SO-9", "--customer", "SUP-1")
    assert result.exit_code != 0
    assert "that partner is not a customer" in result.stderr


def test_correcting_a_receipt_to_a_customer_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    result = invoke("receipt", "supplier", "DN-2", "--supplier", "CUS-1")
    assert result.exit_code != 0
    assert "that partner is not a supplier" in result.stderr


def test_correcting_an_order_to_a_supplier_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    result = invoke("order", "customer", "SO-2", "--customer", "SUP-1")
    assert result.exit_code != 0
    assert "that partner is not a customer" in result.stderr


def test_a_lot_from_a_customer_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "supplier", "L-1", "--supplier", "CUS-1")
    assert result.exit_code != 0
    assert "that partner is not a supplier" in result.stderr


def test_a_bill_for_a_supplier_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke(
        "invoice",
        "issue",
        "--number",
        "INV-9",
        "--customer",
        "SUP-1",
        "--from",
        "2026-12-01",
        "--to",
        "2026-12-28",
    )
    assert result.exit_code != 0
    assert "that partner is not a customer" in result.stderr


def test_the_right_side_still_works(invoke: Invoke) -> None:
    seed_open_order(invoke)
    assert invoke("receipt", "add", "--number", "DN-9", "--supplier", "SUP-1").exit_code == 0
    assert invoke("order", "add", "--number", "SO-9", "--customer", "CUS-1").exit_code == 0
