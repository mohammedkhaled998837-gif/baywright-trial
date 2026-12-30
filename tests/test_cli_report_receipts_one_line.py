"""The one-line-receipts report: deliveries that carried one product."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_receipt_with_one_line_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "receipts-one-line").stdout)
    assert report["count"] == 1
    assert report["receipts"][0]["number"] == "DN-1"
    assert report["receipts"][0]["units"] == "10"
    result = invoke("report", "receipts-one-line")
    assert "1 posted receipts carry a single line" in result.stdout


def test_a_receipt_with_two_lines_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--lot",
        "L-2",
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "add-line", "DN-2", "--item", "SOAP-1", "--quantity", "2", "--lot", "L-3")
    invoke("receipt", "post", "DN-2")
    result = invoke("report", "receipts-one-line")
    assert "DN-2" not in result.stdout


def test_a_draft_receipt_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "2",
        "--lot",
        "L-2",
        "--expires",
        "2027-06-01",
    )
    result = invoke("report", "receipts-one-line")
    assert "DN-2" not in result.stdout


def test_a_book_with_no_receipt_says_none_carries_one(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "receipts-one-line")
    assert result.exit_code == 0
    assert "no posted receipt carries a single line" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "receipts.csv"
    result = invoke("report", "receipts-one-line", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "RECEIPT,SUPPLIER,UNITS,POSTED ON"
