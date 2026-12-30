"""The carrier-suppliers report: one company bringing and carrying."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_partner_with_both_roles_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "partner",
        "add",
        "--code",
        "HAUL-1",
        "--name",
        "Delta Freight",
        "--role",
        "supplier",
        "--role",
        "carrier",
    )
    report = json.loads(invoke("--json", "report", "partners-carrier-supplier").stdout)
    assert report["count"] == 1
    assert report["partners"][0]["code"] == "HAUL-1"
    result = invoke("report", "partners-carrier-supplier")
    assert "1 partners both bring and carry stock" in result.stdout


def test_a_carrier_only_partner_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "HAUL-1", "--name", "Delta Freight", "--role", "carrier")
    result = invoke("report", "partners-carrier-supplier")
    assert "HAUL-1" not in result.stdout
    assert "no partner both brings and carries stock" in result.stdout


def test_a_book_with_no_partner_says_nobody_does_both(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-carrier-supplier")
    assert result.exit_code == 0
    assert "no partner both brings and carries stock" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke(
        "partner",
        "add",
        "--code",
        "HAUL-1",
        "--name",
        "Delta Freight",
        "--role",
        "supplier",
        "--role",
        "carrier",
    )
    target = tmp_path / "carriers.csv"
    result = invoke("report", "partners-carrier-supplier", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME"
