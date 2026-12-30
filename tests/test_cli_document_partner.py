"""`bay receipt supplier` and `bay order customer`: correcting a draft's partner."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_draft_receipt_takes_the_right_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    changed = json.loads(
        invoke("--json", "receipt", "supplier", "DN-2", "--supplier", "SUP-2").stdout
    )
    assert changed["supplier"] == "SUP-2"
    printed = invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")
    assert "DN-2 came from SUP-2" in printed.stdout


def test_a_posted_receipt_keeps_its_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    result = invoke("receipt", "supplier", "DN-1", "--supplier", "SUP-2")
    assert result.exit_code != 0
    assert "already moved stock" in result.stderr


def test_a_customer_is_not_a_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    result = invoke("receipt", "supplier", "DN-2", "--supplier", "CUS-1")
    assert result.exit_code != 0
    assert "not a supplier" in result.stderr


def test_a_draft_order_takes_the_right_customer(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    changed = json.loads(
        invoke("--json", "order", "customer", "SO-2", "--customer", "CUS-2").stdout
    )
    assert changed["customer"] == "CUS-2"
    printed = invoke("order", "customer", "SO-2", "--customer", "CUS-2")
    assert "SO-2 is for CUS-2" in printed.stdout


def test_an_open_order_keeps_its_customer(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    result = invoke("order", "customer", "SO-1", "--customer", "CUS-2")
    assert result.exit_code != 0
    assert "only a draft order" in result.stderr
