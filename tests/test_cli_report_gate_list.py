"""`bay report gate-list`: the suppliers the door can ring."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_only_suppliers_with_a_number_are_on_it(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "gate-list")
    assert "no supplier has a number" in printed.stdout
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    payload = json.loads(invoke("--json", "report", "gate-list").stdout)
    assert payload["count"] == 1
    assert payload["suppliers"][0]["code"] == "SUP-1"
    assert payload["suppliers"][0]["phone"] == "01061998837"
    listed = invoke("report", "gate-list")
    assert "Nile Dairy" in listed.stdout
    assert "1 suppliers the gate can ring" in listed.stdout


def test_a_customer_with_a_number_is_not_on_it(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "CUS-1", "--phone", "01000000000")
    payload = json.loads(invoke("--json", "report", "gate-list").stdout)
    assert payload["count"] == 0


def test_the_list_is_sorted_by_name(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    invoke("partner", "phone", "SUP-2", "--phone", "01000000000")
    payload = json.loads(invoke("--json", "report", "gate-list").stdout)
    assert [row["name"] for row in payload["suppliers"]] == ["Delta Foods", "Nile Dairy"]


def test_the_list_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "phone", "SUP-1", "--phone", "01061998837")
    written = invoke("report", "gate-list", "--csv", "-")
    assert written.stdout.splitlines()[0] == "NAME,CODE,NUMBER"
    assert "Nile Dairy,SUP-1,01061998837" in written.stdout
