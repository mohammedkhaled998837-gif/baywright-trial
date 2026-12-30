"""`bay report putaway-lag`: how long received stock waited for a shelf."""

from __future__ import annotations

import json

from baywright.db.connection import Database
from tests.conftest import Invoke, seed_open_order


def test_a_placed_receipt_shows_its_wait(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "putaway-lag").stdout)
    assert payload["checked"] == 1
    assert payload["unplaced"] == 0
    row = payload["rows"][0]
    assert row["number"] == "DN-1"
    assert row["placed_at"] is not None
    assert row["minutes"] is not None
    printed = invoke("report", "putaway-lag")
    assert "DN-1" in printed.stdout
    assert "1 posted receipts, 0 never placed" in printed.stdout


def test_an_unplaced_receipt_says_so(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute("DELETE FROM stock_move WHERE reference_type = 'putaway'")
    payload = json.loads(invoke("--json", "report", "putaway-lag").stdout)
    assert payload["unplaced"] == 1
    assert payload["longest"] is None
    assert payload["rows"][0]["minutes"] is None
    printed = invoke("report", "putaway-lag")
    assert "never placed" in printed.stdout
    assert "1 posted receipts, 1 never placed" in printed.stdout


def test_a_draft_receipt_is_not_checked(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    payload = json.loads(invoke("--json", "report", "putaway-lag").stdout)
    assert payload["checked"] == 1
    assert [row["number"] for row in payload["rows"]] == ["DN-1"]


def test_a_wait_over_an_hour_prints_in_hours(invoke: Invoke, database: Database) -> None:
    seed_open_order(invoke)
    with database.transaction() as tx:
        tx.execute(
            "UPDATE stock_move SET occurred_at = '2027-01-01T00:00:00+00:00'"
            " WHERE reference_type = 'putaway'"
        )
        tx.execute(
            "UPDATE receipt SET posted_at = '2026-12-31T20:00:00+00:00' WHERE number = 'DN-1'"
        )
    printed = invoke("report", "putaway-lag")
    assert "4h 00m" in printed.stdout


def test_nothing_posted_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "putaway-lag")
    assert "no receipt has been posted yet" in printed.stdout
