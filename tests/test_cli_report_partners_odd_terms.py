"""The odd-terms report: customers on terms nobody works in."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_on_eleven_days_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "11")
    report = json.loads(invoke("--json", "report", "partners-odd-terms").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    assert report["customers"][0]["days"] == 11
    result = invoke("report", "partners-odd-terms")
    assert "1 customers are on unusual terms" in result.stdout


def test_a_customer_on_thirty_days_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
    result = invoke("report", "partners-odd-terms")
    assert result.exit_code == 0
    assert "every customer is on terms somebody works in" in result.stdout


def test_a_customer_with_no_terms_is_not_odd(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "partners-odd-terms")
    assert "CUS-1" not in result.stdout
    assert "every customer is on terms somebody works in" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "11")
    target = tmp_path / "terms.csv"
    result = invoke("report", "partners-odd-terms", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME,DAYS"
