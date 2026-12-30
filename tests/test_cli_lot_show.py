"""`bay lot show`: one lot in full."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_lot_shows_its_item_supplier_and_units(invoke: Invoke) -> None:
    seed_open_order(invoke)
    shown = json.loads(invoke("--json", "lot", "show", "L-1").stdout)
    assert shown["code"] == "L-1"
    assert shown["sku"] == "MILK-1"
    assert shown["supplier"] == "SUP-1"
    assert shown["status"] == "available"
    assert shown["quantity"] == "10"
    assert shown["places"] == 1
    printed = invoke("lot", "show", "L-1")
    assert "lot L-1 of MILK-1 Milk 1L" in printed.stdout
    assert "supplier SUP-1" in printed.stdout
    assert "10 units in 1 places" in printed.stdout


def test_a_lot_on_hold_shows_why(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    printed = invoke("lot", "show", "L-1")
    assert "status hold" in printed.stdout
    assert "held because damaged pallet" in printed.stdout


def test_an_unknown_lot_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "show", "L-404")
    assert result.exit_code != 0
    assert "lot does not exist" in result.stderr
