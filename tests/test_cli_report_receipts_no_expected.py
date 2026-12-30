"""The unannounced-receipts report: draft receipts with no expected date."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_dated_draft_receipt_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1", "--expected", "2026-03-05")
    result = invoke("report", "receipts-no-expected")
    assert result.exit_code == 0
    assert "every draft receipt has an expected date" in result.stdout


def test_an_undated_draft_receipt_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    report = json.loads(invoke("--json", "report", "receipts-no-expected").stdout)
    assert report["count"] == 1
    assert report["receipts"][0]["number"] == "DN-2"
    assert report["receipts"][0]["supplier"] == "SUP-1"
    result = invoke("report", "receipts-no-expected")
    assert "1 draft receipts have no expected date" in result.stdout


def test_a_posted_receipt_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "receipts-no-expected")
    assert "DN-1" not in result.stdout
    assert "every draft receipt has an expected date" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    target = tmp_path / "unannounced.csv"
    result = invoke("report", "receipts-no-expected", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "RECEIPT,SUPPLIER,WRITTEN AT"
