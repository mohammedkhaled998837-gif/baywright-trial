"""`bay partner phone`: the number a partner is rung on."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_number_is_recorded_and_shown(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(
        invoke("--json", "partner", "phone", "SUP-1", "--phone", "+20 106 199 8837").stdout
    )
    assert changed["phone"] == "+20 106 199 8837"
    printed = invoke("partner", "phone", "SUP-1", "--phone", "+20 106 199 8837")
    assert "SUP-1 is rung on +20 106 199 8837" in printed.stdout
    shown = json.loads(invoke("--json", "partner", "show", "SUP-1").stdout)
    assert shown["phone"] == "+20 106 199 8837"


def test_a_number_can_be_read_back(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    read = json.loads(invoke("--json", "partner", "phone", "SUP-1").stdout)
    assert read["phone"] == "01061998837"
    printed = invoke("partner", "phone", "SUP-1")
    assert "SUP-1 is rung on 01061998837" in printed.stdout


def test_a_partner_without_a_number_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("partner", "phone", "CUS-1")
    assert "CUS-1 has no telephone number" in printed.stdout


def test_a_number_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    printed = invoke("partner", "phone", "SUP-1", "--clear")
    assert "SUP-1 has no telephone number now" in printed.stdout
    shown = json.loads(invoke("--json", "partner", "show", "SUP-1").stdout)
    assert shown["phone"] is None


def test_a_letter_in_a_number_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("partner", "phone", "SUP-1", "--phone", "01061ABC9837")
    assert result.exit_code != 0
    assert "digits, spaces and dashes" in result.stderr


def test_a_number_that_is_too_short_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("partner", "phone", "SUP-1", "--phone", "12345")
    assert result.exit_code != 0
    assert "between 6 and 20 digits" in result.stderr


def test_both_flags_together_are_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("partner", "phone", "SUP-1", "--phone", "01061998837", "--clear")
    assert result.exit_code != 0
