"""A receipt line refuses an expiry the lot itself would refuse at posting."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_line_that_expires_before_the_receipt_day_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    result = invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--lot",
        "L-OLD",
        "--expires",
        "2020-01-01",
    )
    assert result.exit_code != 0
    assert "cannot expire on or before the receipt day" in result.stderr
    shown = json.loads(invoke("--json", "receipt", "show", "DN-2").stdout)
    assert shown["lines"] == []


def test_a_line_that_expires_later_is_accepted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    result = invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "1",
        "--lot",
        "L-NEW",
        "--expires",
        "2027-06-01",
    )
    assert result.exit_code == 0
    posted = invoke("receipt", "post", "DN-2")
    assert posted.exit_code == 0


def test_the_lot_rule_still_refuses_a_past_expiry_on_its_own_path(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("lot", "add", "--item", "MILK-1", "--code", "L-OLD", "--expires", "2020-01-01")
    assert result.exit_code != 0
    assert "expires" in result.stderr
