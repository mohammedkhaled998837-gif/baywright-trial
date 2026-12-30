"""`bay receipt history` and `bay order history`: who changed a document and when."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_receipt_history_names_the_changes(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")
    payload = json.loads(invoke("--json", "receipt", "history", "DN-2").stdout)
    assert payload["receipt"] == "DN-2"
    actions = [entry["action"] for entry in payload["history"]]
    assert "receipt.supplier" in actions
    printed = invoke("receipt", "history", "DN-2")
    assert "receipt.supplier" in printed.stdout
    assert "changes on DN-2" in printed.stdout


def test_a_new_document_shows_only_its_creation(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-3", "--supplier", "SUP-1")
    printed = invoke("receipt", "history", "DN-3")
    assert "1 changes on DN-3" in printed.stdout
    assert "receipt.create" in printed.stdout


def test_an_order_history_reads_its_own_rows(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "customer", "SO-2", "--customer", "CUS-2")
    payload = json.loads(invoke("--json", "order", "history", "SO-2").stdout)
    assert payload["order"] == "SO-2"
    assert payload["history"][0]["action"] == "order.customer"


def test_the_limit_is_respected(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "customer", "SO-2", "--customer", "CUS-2")
    payload = json.loads(invoke("--json", "order", "history", "SO-2", "--limit", "1").stdout)
    assert len(payload["history"]) == 1


def test_an_unknown_document_is_refused(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("order", "history", "SO-404")
    assert result.exit_code != 0
