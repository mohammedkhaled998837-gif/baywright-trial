"""The untimed-customers report: customers nobody set payment terms for."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_with_terms_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
    result = invoke("report", "partners-no-terms")
    assert result.exit_code == 0
    assert "every customer has payment terms" in result.stdout


def test_a_customer_with_no_terms_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "partners-no-terms").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    result = invoke("report", "partners-no-terms")
    assert "1 customers have no payment terms" in result.stdout


def test_a_supplier_with_no_terms_is_not_a_customer(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
    result = invoke("report", "partners-no-terms")
    assert "SUP-1" not in result.stdout
    assert "every customer has payment terms" in result.stdout


def test_a_book_with_no_partner_says_every_customer_has_terms(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-no-terms")
    assert result.exit_code == 0
    assert "every customer has payment terms" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "terms.csv"
    result = invoke("report", "partners-no-terms", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
