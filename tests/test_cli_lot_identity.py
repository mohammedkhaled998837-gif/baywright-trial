"""`bay lot recode` and `bay lot received`: correcting how a lot is named and dated."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_lot_code_is_corrected(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(invoke("--json", "lot", "recode", "L-1", "--code", "L-10").stdout)
    assert changed["code"] == "L-10"
    shown = json.loads(invoke("--json", "lot", "show", "L-10").stdout)
    assert shown["code"] == "L-10"
    printed = invoke("lot", "recode", "L-10", "--code", "L-11")
    assert "lot is now L-11" in printed.stdout


def test_a_code_another_lot_holds_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "add", "--item", "MILK-1", "--code", "L-2", "--expires", "2027-06-01")
    result = invoke("lot", "recode", "L-1", "--code", "L-2")
    assert result.exit_code != 0
    assert "already belongs to this item" in result.stderr


def test_a_code_of_the_wrong_shape_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "recode", "L-1", "--code", "lot one")
    assert result.exit_code != 0


def test_the_arrival_day_is_corrected(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(invoke("--json", "lot", "received", "L-1", "--on", "2026-03-02").stdout)
    assert changed["received_on"] == "2026-03-02"
    shown = json.loads(invoke("--json", "lot", "show", "L-1").stdout)
    assert shown["received_on"] == "2026-03-02"
    printed = invoke("lot", "received", "L-1", "--on", "2026-03-02")
    assert "arrived 2026-03-02" in printed.stdout
