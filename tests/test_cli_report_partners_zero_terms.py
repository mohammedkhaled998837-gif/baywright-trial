"""The zero-terms report: customers given no days to pay."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_on_zero_days_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "0")
    report = json.loads(invoke("--json", "report", "partners-zero-terms").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    result = invoke("report", "partners-zero-terms")
    assert "1 customers are on zero days" in result.stdout


def test_a_customer_with_thirty_days_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
    result = invoke("report", "partners-zero-terms")
    assert result.exit_code == 0
    assert "no customer is on zero days" in result.stdout


def test_a_customer_with_no_terms_at_all_is_not_zero(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "partners-zero-terms")
    assert "CUS-1" not in result.stdout
    assert "no customer is on zero days" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "0")
    target = tmp_path / "zero.csv"
    result = invoke("report", "partners-zero-terms", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
