"""`bay receipt expected`: correcting the day a delivery lands."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_an_expected_date_is_recorded(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    changed = json.loads(
        invoke("--json", "receipt", "expected", "DN-2", "--on", "2027-02-01").stdout
    )
    assert changed["expected_on"] == "2027-02-01"
    printed = invoke("receipt", "expected", "DN-2")
    assert "is expected on 2027-02-01" in printed.stdout


def test_an_expected_date_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", "2027-02-01")
    cleared = json.loads(invoke("--json", "receipt", "expected", "DN-2", "--clear").stdout)
    assert cleared["expected_on"] == ""
    result = invoke("receipt", "expected", "DN-2", "--clear")
    assert "has no expected date now" in result.stdout


def test_a_posted_receipt_cannot_be_moved(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("receipt", "expected", "DN-1", "--on", "2027-02-01")
    assert result.exit_code != 0
    assert "has arrived" in result.stderr


def test_giving_both_flags_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    result = invoke("receipt", "expected", "DN-2", "--on", "2027-02-01", "--clear")
    assert result.exit_code != 0
