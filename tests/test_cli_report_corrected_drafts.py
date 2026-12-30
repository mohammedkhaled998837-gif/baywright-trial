"""`bay report corrected-drafts`: documents put right after they were written."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from tests.conftest import Invoke, seed_open_order

SOON = (datetime.now(tz=timezone.utc).date() + timedelta(days=5)).isoformat()


def test_a_corrected_receipt_appears(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")
    payload = json.loads(invoke("--json", "report", "corrected-drafts").stdout)
    assert payload["corrections"] == 1
    assert payload["documents"][0]["number"] == "DN-2"
    assert payload["documents"][0]["kind"] == "receipt"
    assert payload["documents"][0]["status"] == "draft"
    assert payload["settled"] == 0


def test_two_corrections_on_one_document_are_one_row(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")
    invoke("receipt", "expected", "DN-2", "--on", SOON)
    payload = json.loads(invoke("--json", "report", "corrected-drafts").stdout)
    assert payload["corrections"] == 2
    assert len(payload["documents"]) == 1
    assert payload["documents"][0]["changes"] == 2
    assert payload["documents"][0]["last_action"] == "receipt.expected"


def test_a_corrected_order_is_counted_separately(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "customer", "SO-2", "--customer", "CUS-2")
    printed = invoke("report", "corrected-drafts")
    assert "SO-2" in printed.stdout
    assert "1 corrections on 1 documents" in printed.stdout


def test_nothing_corrected_says_so(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "corrected-drafts")
    assert "no document has been corrected" in printed.stdout


def test_the_limit_is_respected(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "supplier", "DN-2", "--supplier", "SUP-2")
    invoke("receipt", "add", "--number", "DN-3", "--supplier", "SUP-1")
    invoke("receipt", "supplier", "DN-3", "--supplier", "SUP-2")
    payload = json.loads(invoke("--json", "report", "corrected-drafts", "--limit", "1").stdout)
    assert payload["rows"] == 1
    assert len(payload["documents"]) == 1
