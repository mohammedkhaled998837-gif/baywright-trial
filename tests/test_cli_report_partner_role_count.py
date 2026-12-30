"""The partner-roles report: how many partners the warehouse has in each role."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_the_roles_carry_their_partners(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "partner-roles").stdout)
    assert report["count"] >= 1
    roles = {row["role"] for row in report["roles"]}
    assert "supplier" in roles
    assert "customer" in roles
    assert sum(row["share_basis_points"] for row in report["roles"]) == 10_000


def test_a_book_with_no_partner_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partner-roles")
    assert result.exit_code == 0
    assert "no partner has been added yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "partner-roles")
    assert result.exit_code == 0
    assert "PARTNERS" in result.stdout
    assert "most of the records" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "roles.csv"
    result = invoke("report", "partner-roles", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "ROLE,PARTNERS,SHARE %"
