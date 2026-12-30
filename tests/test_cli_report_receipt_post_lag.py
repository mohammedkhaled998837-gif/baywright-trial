"""`bay report receipt-post-lag`: how long a receipt waited to post."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_a_posted_receipt_has_its_wait(invoke: Invoke) -> None:
    seed_open_order(invoke)
    payload = json.loads(invoke("--json", "report", "receipt-post-lag").stdout)
    receipt = payload["receipts"][0]
    assert receipt["number"] == "DN-1"
    assert receipt["posted_at"] is not None
    assert receipt["minutes"] >= 0
    assert payload["waiting"] == 0
    printed = invoke("report", "receipt-post-lag")
    assert "1 receipts, 0 still draft" in printed.stdout


def test_a_draft_receipt_is_counted_as_waiting(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    payload = json.loads(invoke("--json", "report", "receipt-post-lag").stdout)
    assert payload["waiting"] == 1
    draft = [row for row in payload["receipts"] if row["number"] == "DN-2"][0]
    assert draft["posted_at"] is None
    assert draft["minutes"] is None


def test_a_cancelled_receipt_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke("receipt", "cancel", "DN-2")
    payload = json.loads(invoke("--json", "report", "receipt-post-lag").stdout)
    assert [row["number"] for row in payload["receipts"]] == ["DN-1"]


def test_the_page_can_be_written_as_csv(invoke: Invoke) -> None:
    seed_open_order(invoke)
    written = invoke("report", "receipt-post-lag", "--csv", "-")
    assert written.stdout.splitlines()[0] == "RECEIPT,OPENED,POSTED,MINUTES"
    assert written.stdout.splitlines()[1].startswith("DN-1,")


def test_no_receipt_at_all_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "receipt-post-lag")
    assert "no receipt has been written yet" in printed.stdout
