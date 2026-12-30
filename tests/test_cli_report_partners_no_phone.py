"""`bay report partners-no-phone`: suppliers and customers nobody can ring."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_both_sides_are_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "partners-no-phone").stdout)
    assert payload["count"] == 2
    assert [row["code"] for row in payload["partners"]] == ["CUS-1", "SUP-1"]
    assert payload["partners"][0]["side"] == "customer"
    assert payload["partners"][1]["side"] == "supplier"
    printed = invoke("report", "partners-no-phone")
    assert "2 partners with no number, 1 of them suppliers" in printed.stdout


def test_a_recorded_number_takes_the_partner_off_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    payload = json.loads(invoke("--json", "report", "partners-no-phone").stdout)
    assert [row["code"] for row in payload["partners"]] == ["CUS-1"]


def test_a_partner_on_both_sides_is_listed_twice(invoke: Invoke) -> None:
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
    payload = json.loads(invoke("--json", "report", "partners-no-phone").stdout)
    sides = [row["side"] for row in payload["partners"] if row["code"] == "BOTH-1"]
    assert sides == ["customer", "supplier"]


def test_every_partner_with_a_number_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    invoke("partner", "phone", "CUS-1", "--phone", "01000000000")
    printed = invoke("report", "partners-no-phone")
    assert "every live partner has a telephone number" in printed.stdout
