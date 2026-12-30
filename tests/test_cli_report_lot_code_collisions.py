"""The colliding-codes report: one lot code on two items."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_one_code_on_two_items_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("lot", "add", "--item", "SOAP-1", "--code", "L-1")
    report = json.loads(invoke("--json", "report", "lot-code-collisions").stdout)
    assert report["count"] == 1
    assert report["codes"][0]["code"] == "L-1"
    assert report["codes"][0]["skus"] == ["MILK-1", "SOAP-1"]
    result = invoke("report", "lot-code-collisions")
    assert "1 lot codes are shared by more than one item" in result.stdout


def test_codes_used_once_are_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "lot-code-collisions")
    assert result.exit_code == 0
    assert "every lot code belongs to one item" in result.stdout


def test_a_book_with_no_lot_says_every_code_is_one_item(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "lot-code-collisions")
    assert result.exit_code == 0
    assert "every lot code belongs to one item" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("lot", "add", "--item", "SOAP-1", "--code", "L-1")
    target = tmp_path / "codes.csv"
    result = invoke("report", "lot-code-collisions", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOT CODE,SKUS"
