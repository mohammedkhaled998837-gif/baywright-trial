"""The unreachable-customers report: customers with no email address."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_with_an_email_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke(
        "partner",
        "add",
        "--code",
        "CUS-1",
        "--name",
        "Cafe Nile",
        "--role",
        "customer",
        "--email",
        "orders@cafenile.example",
    )
    result = invoke("report", "partners-no-email")
    assert result.exit_code == 0
    assert "every customer has an email address" in result.stdout


def test_a_customer_with_no_email_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "partners-no-email").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    result = invoke("report", "partners-no-email")
    assert "1 customers have no email address" in result.stdout


def test_a_supplier_with_no_email_is_not_a_customer(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
    result = invoke("report", "partners-no-email")
    assert "SUP-1" not in result.stdout
    assert "every customer has an email address" in result.stdout


def test_a_book_with_no_partner_says_every_customer_has_one(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-no-email")
    assert result.exit_code == 0
    assert "every customer has an email address" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "emails.csv"
    result = invoke("report", "partners-no-email", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
