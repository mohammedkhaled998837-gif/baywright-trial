"""The both-sides report: one partner on both sides of the book."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_only_partner_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "partners-both-roles")
    assert result.exit_code == 0
    assert "no partner is on both sides of the book" in result.stdout


def test_a_partner_with_both_roles_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "partner",
        "add",
        "--code",
        "BOTH-1",
        "--name",
        "Delta Foods",
        "--role",
        "supplier",
        "--role",
        "customer",
    )
    report = json.loads(invoke("--json", "report", "partners-both-roles").stdout)
    assert report["count"] == 1
    assert report["partners"][0]["code"] == "BOTH-1"
    result = invoke("report", "partners-both-roles")
    assert "1 partners are both a supplier and a customer" in result.stdout


def test_a_book_with_no_partner_says_nobody_is_on_both_sides(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-both-roles")
    assert result.exit_code == 0
    assert "no partner is on both sides of the book" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke(
        "partner",
        "add",
        "--code",
        "BOTH-1",
        "--name",
        "Delta Foods",
        "--role",
        "supplier",
        "--role",
        "customer",
    )
    target = tmp_path / "both.csv"
    result = invoke("report", "partners-both-roles", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
