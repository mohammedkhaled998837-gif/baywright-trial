"""`bay item history` and `bay lot history`: what was changed on a master record."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order
from tests.test_cli_invoice import TOMORROW, YESTERDAY, price_a_period


def test_an_item_history_names_its_changes(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "rename", "MILK-1", "--name", "Milk 1L")
    payload = json.loads(invoke("--json", "item", "history", "MILK-1").stdout)
    assert payload["item"] == "MILK-1"
    actions = [entry["action"] for entry in payload["history"]]
    assert "item.rename" in actions
    printed = invoke("item", "history", "MILK-1")
    assert "changes on MILK-1" in printed.stdout


def test_an_item_history_respects_the_limit(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "rename", "MILK-1", "--name", "Milk 1L")
    payload = json.loads(invoke("--json", "item", "history", "MILK-1", "--limit", "1").stdout)
    assert len(payload["history"]) == 1


def test_a_lot_history_names_its_changes(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("lot", "hold", "L-1", "--reason", "damaged pallet")
    payload = json.loads(invoke("--json", "lot", "history", "L-1").stdout)
    assert payload["lot"] == "L-1"
    assert payload["history"]
    printed = invoke("lot", "history", "L-1")
    assert "changes on L-1" in printed.stdout


def test_an_unknown_item_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("item", "history", "NOPE-1")
    assert result.exit_code != 0


def test_an_invoice_history_names_its_changes(invoke: Invoke) -> None:
    price_a_period(invoke)
    invoke(
        "invoice",
        "issue",
        "--number",
        "INV-1",
        "--customer",
        "CUS-1",
        "--from",
        YESTERDAY,
        "--to",
        TOMORROW,
    )
    payload = json.loads(invoke("--json", "invoice", "history", "INV-1").stdout)
    assert payload["invoice"] == "INV-1"
    assert any(entry["action"].startswith("invoice.") for entry in payload["history"])
    printed = invoke("invoice", "history", "INV-1")
    assert "changes on INV-1" in printed.stdout


def test_a_location_history_names_its_changes(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "location",
        "resize",
        "A-01-01",
        "--capacity",
        "150",
    )
    payload = json.loads(invoke("--json", "location", "history", "A-01-01").stdout)
    assert payload["location"] == "A-01-01"
    actions = [entry["action"] for entry in payload["history"]]
    assert any(action.startswith("location.") for action in actions)
    printed = invoke("location", "history", "A-01-01")
    assert "changes on A-01-01" in printed.stdout


def test_an_unknown_location_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("location", "history", "Z-99")
    assert result.exit_code != 0
