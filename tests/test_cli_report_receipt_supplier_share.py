"""The supplier-share report: what part of the receipts each supplier sends."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_supplier_carries_its_receipts_and_share(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-supplier-share").stdout)
    assert report["count"] >= 1
    row = report["suppliers"][0]
    assert row["supplier"] == "SUP-1"
    assert row["receipts"] >= 1
    assert row["posted"] <= row["receipts"]
    assert row["share_basis_points"] == 10_000


def test_a_book_with_no_receipt_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipt-supplier-share")
    assert result.exit_code == 0
    assert "no receipt has been created yet" in result.stdout


def test_the_shares_add_up_to_the_whole(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipt-supplier-share").stdout)
    assert sum(row["share_basis_points"] for row in report["suppliers"]) == 10_000


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "receipt-supplier-share")
    assert result.exit_code == 0
    assert "POSTED" in result.stdout
    assert "of the trucks" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "suppliers.csv"
    result = invoke("report", "receipt-supplier-share", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SUPPLIER,RECEIPTS,POSTED,SHARE %"
