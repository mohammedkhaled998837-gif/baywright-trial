"""The unused-suppliers report: suppliers no receipt names."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_supplier_with_a_receipt_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "suppliers-never-used")
    assert result.exit_code == 0
    assert "every supplier has been received from" in result.stdout


def test_a_supplier_with_no_receipt_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    report = json.loads(invoke("--json", "report", "suppliers-never-used").stdout)
    assert report["count"] == 1
    assert report["suppliers"][0]["code"] == "SUP-2"
    result = invoke("report", "suppliers-never-used")
    assert "1 suppliers have never been received from" in result.stdout


def test_a_customer_is_not_a_supplier(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "suppliers-never-used")
    assert "CUS-1" not in result.stdout


def test_a_book_with_no_partner_says_every_supplier_was_used(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "suppliers-never-used")
    assert result.exit_code == 0
    assert "every supplier has been received from" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Delta Foods", "--role", "supplier")
    target = tmp_path / "suppliers.csv"
    result = invoke("report", "suppliers-never-used", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
