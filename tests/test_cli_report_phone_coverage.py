"""`bay report phone-coverage`: how many partners can be rung."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_both_sides_are_counted(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "phone-coverage").stdout)
    assert payload["partners"] == 2
    assert payload["with_number"] == 0
    sides = {side["side"]: side for side in payload["sides"]}
    assert sides["supplier"]["partners"] == 1
    assert sides["customer"]["without"] == 1
    assert sides["customer"]["share"] == 0.0
    printed = invoke("report", "phone-coverage")
    assert "0 of 2 live partners can be rung" in printed.stdout


def test_a_recorded_number_moves_the_share(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    payload = json.loads(invoke("--json", "report", "phone-coverage").stdout)
    assert payload["with_number"] == 1
    sides = {side["side"]: side for side in payload["sides"]}
    assert sides["supplier"]["share"] == 1.0
    assert sides["customer"]["share"] == 0.0


def test_a_partner_on_both_sides_counts_twice(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "partner",
        "add",
        "--code",
        "BOTH-1",
        "--name",
        "Nile Both",
        "--role",
        "supplier",
        "--role",
        "customer",
    )
    payload = json.loads(invoke("--json", "report", "phone-coverage").stdout)
    assert payload["partners"] == 4
