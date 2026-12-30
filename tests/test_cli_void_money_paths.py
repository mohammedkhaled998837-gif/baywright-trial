"""A void bill refuses money on every path, not just on the fee path."""

from __future__ import annotations

from tests.conftest import Invoke
from tests.test_cli_report_calls import an_invoice


def _voided(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    invoke("invoice", "void", "INV-1", "--reason", "billed the wrong customer")


def test_a_payment_on_a_void_bill_says_it_is_void(invoke: Invoke) -> None:
    _voided(invoke)
    result = invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    assert result.exit_code != 0
    assert "this invoice is void" in result.stderr
    assert "billed the wrong customer" in result.stderr


def test_a_credit_on_a_void_bill_says_it_is_void(invoke: Invoke) -> None:
    _voided(invoke)
    result = invoke("invoice", "credit", "INV-1", "--amount", "1.00", "--reason", "wrong pallet")
    assert result.exit_code != 0
    assert "this invoice is void" in result.stderr


def test_a_write_off_on_a_void_bill_says_it_is_void(invoke: Invoke) -> None:
    _voided(invoke)
    result = invoke("invoice", "write-off", "INV-1", "--reason", "gone")
    assert result.exit_code != 0
    assert "this invoice is void" in result.stderr


def test_a_fee_on_a_void_bill_says_it_is_void(invoke: Invoke) -> None:
    _voided(invoke)
    result = invoke("invoice", "fee", "INV-1", "--amount", "1.00", "--reason", "handling")
    assert result.exit_code != 0
    assert "this invoice is void" in result.stderr


def test_the_same_money_on_a_live_bill_still_works(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    paid = invoke("invoice", "pay", "INV-1", "--amount", "1.00")
    assert paid.exit_code == 0


def test_a_charge_taken_back_on_a_void_bill_says_it_is_void(invoke: Invoke) -> None:
    _voided(invoke)
    result = invoke("invoice", "uncharge", "INV-1", "--amount", "1.00", "--reason", "wrong fee")
    assert result.exit_code != 0
    assert "this invoice is void" in result.stderr
    assert "billed the wrong customer" in result.stderr
