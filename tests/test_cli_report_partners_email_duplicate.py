"""The shared-address report: one inbox answering for two partners."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_one_address_on_two_partners_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "partner",
        "add",
        "--code",
        "SUP-2",
        "--name",
        "Delta Foods",
        "--role",
        "supplier",
        "--email",
        "accounts@nile.example",
    )
    invoke(
        "partner",
        "add",
        "--code",
        "CUS-2",
        "--name",
        "Nile Cafe",
        "--role",
        "customer",
        "--email",
        " Accounts@Nile.Example ",
    )
    report = json.loads(invoke("--json", "report", "partners-email-duplicate").stdout)
    assert report["count"] == 1
    assert report["addresses"][0]["codes"] == ["CUS-2", "SUP-2"]
    result = invoke("report", "partners-email-duplicate")
    assert "1 addresses are shared by more than one partner" in result.stdout


def test_partners_with_their_own_addresses_are_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "partner",
        "add",
        "--code",
        "SUP-2",
        "--name",
        "Delta Foods",
        "--role",
        "supplier",
        "--email",
        "accounts@delta.example",
    )
    result = invoke("report", "partners-email-duplicate")
    assert result.exit_code == 0
    assert "every partner has its own email address" in result.stdout


def test_partners_with_no_address_are_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "partners-email-duplicate")
    assert result.exit_code == 0
    assert "every partner has its own email address" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    for code, name, role in (
        ("SUP-2", "Delta Foods", "supplier"),
        ("CUS-2", "Nile Cafe", "customer"),
    ):
        invoke(
            "partner",
            "add",
            "--code",
            code,
            "--name",
            name,
            "--role",
            role,
            "--email",
            "accounts@nile.example",
        )
    target = tmp_path / "addresses.csv"
    result = invoke("report", "partners-email-duplicate", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "ADDRESS,CODES"
