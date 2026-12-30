"""The zero-limit report: customers allowed to owe nothing."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_limited_to_zero_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0")
    report = json.loads(invoke("--json", "report", "partners-credit-zero").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    result = invoke("report", "partners-credit-zero")
    assert "1 customers may owe nothing" in result.stdout


def test_a_customer_with_a_limit_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "5000.00")
    result = invoke("report", "partners-credit-zero")
    assert result.exit_code == 0
    assert "no customer is limited to zero" in result.stdout


def test_a_customer_with_no_limit_is_not_zero(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "partners-credit-zero")
    assert "CUS-1" not in result.stdout
    assert "no customer is limited to zero" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0")
    target = tmp_path / "zero.csv"
    result = invoke("report", "partners-credit-zero", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
