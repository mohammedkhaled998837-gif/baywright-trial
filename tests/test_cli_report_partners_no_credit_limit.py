"""The uncapped-customers report: customers nothing caps what they may owe."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_with_a_limit_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "5000.00")
    result = invoke("report", "partners-no-credit-limit")
    assert result.exit_code == 0
    assert "every customer has a credit limit" in result.stdout


def test_a_customer_with_no_limit_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "partners-no-credit-limit").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    result = invoke("report", "partners-no-credit-limit")
    assert "1 customers have no credit limit" in result.stdout


def test_a_supplier_is_never_capped(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "5000.00")
    result = invoke("report", "partners-no-credit-limit")
    assert "SUP-1" not in result.stdout
    assert "every customer has a credit limit" in result.stdout


def test_a_book_with_no_partner_says_every_customer_is_capped(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-no-credit-limit")
    assert result.exit_code == 0
    assert "every customer has a credit limit" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "limits.csv"
    result = invoke("report", "partners-no-credit-limit", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
