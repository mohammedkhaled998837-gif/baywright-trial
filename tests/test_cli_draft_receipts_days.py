"""The draft-receipts page: the warehouse day a draft was opened, and who it came from."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke


def a_draft(invoke: Invoke) -> str:
    """A delivery opened and left in draft, with one line on it."""
    invoke("init")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke("receipt", "add-line", "DN-1", "--item", "MILK-1", "--quantity", "10")
    return "DN-1"


def test_a_draft_opened_in_the_evening_is_dated_the_warehouse_day(
    invoke: Invoke, database: Database
) -> None:
    """22:30 UTC is already the second of March three hours ahead, so that is the day it opened."""
    a_draft(invoke)
    with database.transaction() as tx:
        tx.execute("UPDATE receipt SET created_at = '2026-03-01T22:30:00.000000+00:00'")
        tx.execute("UPDATE warehouse SET timezone_offset_hours = 3")
    payload = json.loads(
        invoke("--json", "report", "draft-receipts", "--as-of", "2026-03-03").stdout
    )
    row = payload["receipts"][0]
    assert row["opened"] == "2026-03-02"
    assert row["days_open"] == 1


def test_the_page_names_the_supplier_by_its_code(invoke: Invoke) -> None:
    """The draft is chased against the supplier's code, not the stored identifier."""
    a_draft(invoke)
    payload = json.loads(invoke("--json", "report", "draft-receipts").stdout)
    assert payload["receipts"][0]["supplier"] == "SUP-1"
    printed = invoke("report", "draft-receipts")
    assert "SUP-1" in printed.stdout
    assert "prt_" not in printed.stdout


def test_a_posted_receipt_is_not_a_draft(invoke: Invoke) -> None:
    """Posting the delivery takes it off the page, which is the whole point of the page."""
    a_draft(invoke)
    invoke("receipt", "post", "DN-1")
    payload = json.loads(invoke("--json", "report", "draft-receipts").stdout)
    assert payload["receipts"] == []
