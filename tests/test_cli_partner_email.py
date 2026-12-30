"""`bay partner email`: correcting where a partner is written."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_an_address_is_recorded(invoke: Invoke) -> None:
    seed_open_order(invoke)
    changed = json.loads(
        invoke("--json", "partner", "email", "CUS-1", "--email", "orders@cafe.example").stdout
    )
    assert changed["code"] == "CUS-1"
    assert changed["email"] == "orders@cafe.example"
    shown = json.loads(invoke("--json", "partner", "show", "CUS-1").stdout)
    assert shown["email"] == "orders@cafe.example"
    printed = invoke("partner", "email", "CUS-1", "--email", "orders@cafe.example")
    assert "is written to orders@cafe.example" in printed.stdout


def test_an_address_can_be_cleared(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "email", "CUS-1", "--email", "orders@cafe.example")
    cleared = json.loads(invoke("--json", "partner", "email", "CUS-1", "--clear").stdout)
    assert cleared["email"] == ""
    result = invoke("partner", "email", "CUS-1", "--clear")
    assert "has no email address now" in result.stdout


def test_an_address_that_is_not_one_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("partner", "email", "CUS-1", "--email", "not-an-address")
    assert result.exit_code != 0
    assert "not an address" in result.stderr


def test_giving_both_a_flag_and_clear_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("partner", "email", "CUS-1", "--email", "a@b.example", "--clear")
    assert result.exit_code != 0


def test_no_flag_shows_the_address_it_holds(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "email", "CUS-1", "--email", "orders@cafe.example")
    shown = json.loads(invoke("--json", "partner", "email", "CUS-1").stdout)
    assert shown["email"] == "orders@cafe.example"
    result = invoke("partner", "email", "CUS-1")
    assert result.exit_code == 0
    assert "is written to orders@cafe.example" in result.stdout
