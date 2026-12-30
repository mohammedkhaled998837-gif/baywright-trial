"""`bay lot supplier`: recording which supplier a lot came from."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_supplier_is_recorded_on_an_anonymous_lot(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-7", "--expires", "2027-06-01")
    changed = json.loads(invoke("--json", "lot", "supplier", "L-7", "--supplier", "SUP-1").stdout)
    assert changed["code"] == "L-7"
    assert changed["supplier"] == "SUP-1"
    shown = json.loads(invoke("--json", "lot", "show", "L-7").stdout)
    assert shown["supplier"] == "SUP-1"
    printed = invoke("lot", "supplier", "L-7")
    assert "lot L-7 came from SUP-1" in printed.stdout


def test_a_supplier_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    cleared = json.loads(invoke("--json", "lot", "supplier", "L-1", "--clear").stdout)
    assert cleared["supplier"] == ""
    result = invoke("lot", "supplier", "L-1", "--clear")
    assert "names no supplier now" in result.stdout


def test_a_customer_is_not_a_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "supplier", "L-1", "--supplier", "CUS-1")
    assert result.exit_code != 0
    assert "not a supplier" in result.stderr


def test_an_unknown_supplier_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "supplier", "L-1", "--supplier", "NOPE-1")
    assert result.exit_code != 0
