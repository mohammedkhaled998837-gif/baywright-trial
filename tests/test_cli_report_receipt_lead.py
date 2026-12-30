"""The receipt lead-time page: how long a delivery waited before it was posted."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_posted_receipt_reports_its_lead_time(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "receipt-lead").stdout)
    assert found["count"] == 1
    entry = found["receipts"][0]
    assert entry["receipt"] == "DN-1"
    assert entry["supplier"] == "SUP-1"
    assert entry["days"] == 0
    printed = invoke("report", "receipt-lead")
    assert "DN-1" in printed.stdout
    assert "the slowest was DN-1 at 0 days" in printed.stdout


def test_a_draft_receipt_is_left_out(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    found = json.loads(invoke("--json", "report", "receipt-lead").stdout)
    assert found["count"] == 1
    assert all(entry["receipt"] != "DN-2" for entry in found["receipts"])


def test_the_supplier_view_averages_the_receipts(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "receipt-lead", "--by-supplier").stdout)
    assert found["count"] == 1
    entry = found["suppliers"][0]
    assert entry["supplier"] == "SUP-1"
    assert entry["receipts"] == 1
    assert entry["average_days"] == 0
    assert entry["worst_days"] == 0


def test_a_warehouse_with_no_receipts_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "receipt-lead")
    assert printed.exit_code == 0
    assert "no receipt has been posted yet" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "lead.csv"
    printed = invoke("report", "receipt-lead", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of receipts" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "RECEIPT,SUPPLIER,OPENED,POSTED,DAYS"
    assert lines[1].startswith("DN-1,SUP-1,")
