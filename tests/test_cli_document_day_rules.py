"""A document cannot be dated before it was written, on either path."""

from __future__ import annotations

from tests.conftest import Invoke, seed_open_order
from tests.test_cli_report_calls import an_invoice


def test_a_receipt_cannot_be_expected_before_it_was_written(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    result = invoke("receipt", "expected", "DN-2", "--on", "2020-01-01")
    assert result.exit_code != 0
    assert "before the receipt was written" in result.stderr


def test_an_order_cannot_be_wanted_before_it_was_taken(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    result = invoke("order", "requested", "SO-2", "--on", "2020-01-01")
    assert result.exit_code != 0
    assert "before it was taken" in result.stderr


def test_a_later_day_is_still_accepted_on_both(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    assert invoke("receipt", "expected", "DN-2", "--on", "2027-06-01").exit_code == 0
    assert invoke("order", "requested", "SO-2", "--on", "2027-06-01").exit_code == 0


def test_the_money_paths_keep_the_same_rule(invoke: Invoke) -> None:
    an_invoice(invoke, terms=7)
    paid = invoke("invoice", "pay", "INV-1", "--amount", "1.00", "--paid-on", "2020-01-01")
    assert paid.exit_code != 0
    assert "before the invoice was issued" in paid.stderr


def test_clearing_a_day_is_still_allowed_on_both(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("receipt", "expected", "DN-2", "--on", "2027-06-01")
    invoke("order", "requested", "SO-2", "--on", "2027-06-01")
    assert invoke("receipt", "expected", "DN-2", "--clear").exit_code == 0
    assert invoke("order", "requested", "SO-2", "--clear").exit_code == 0
