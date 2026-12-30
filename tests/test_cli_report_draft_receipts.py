"""The draft-receipt page: deliveries opened and never posted."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()
LATER = (TODAY + timedelta(days=14)).isoformat()


def test_a_warehouse_with_nothing_open_has_no_drafts(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "draft-receipts")
    assert printed.exit_code == 0
    assert "no receipt is still in draft" in printed.stdout


def test_a_draft_receipt_is_listed_with_its_age(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    found = json.loads(invoke("--json", "report", "draft-receipts").stdout)
    assert found["count"] == 1
    entry = found["receipts"][0]
    assert entry["receipt"] == "DN-2"
    assert entry["supplier"] is not None
    assert entry["days_open"] == 0
    assert entry["lines"] == 0
    printed = invoke("report", "draft-receipts")
    assert "DN-2" in printed.stdout
    assert "1 drafts waiting to be posted" in printed.stdout


def test_the_age_grows_and_can_be_filtered(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    aged = json.loads(invoke("--json", "report", "draft-receipts", "--as-of", LATER).stdout)
    assert aged["receipts"][0]["days_open"] == 14
    old = json.loads(
        invoke("--json", "report", "draft-receipts", "--as-of", LATER, "--older-than", "30").stdout
    )
    assert old["count"] == 0


def test_a_posted_receipt_leaves_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "draft-receipts").stdout)
    assert all(entry["receipt"] != "DN-1" for entry in found["receipts"])


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    target = tmp_path / "drafts.csv"
    printed = invoke("report", "draft-receipts", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of receipts" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "RECEIPT,SUPPLIER,OPENED,DAYS OPEN,LINES"
    assert lines[1].startswith("DN-2,")
