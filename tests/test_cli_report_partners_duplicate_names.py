"""The shared-partner report: one company on two records."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_two_partners_with_one_name_are_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", " cafe  nile ", "--role", "customer")
    report = json.loads(invoke("--json", "report", "partners-duplicate-names").stdout)
    assert report["count"] == 1
    assert report["names"][0]["codes"] == ["CUS-1", "CUS-2"]
    result = invoke("report", "partners-duplicate-names")
    assert "1 names are shared by more than one partner" in result.stdout


def test_partners_with_their_own_names_are_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "partners-duplicate-names")
    assert result.exit_code == 0
    assert "every partner answers to its own name" in result.stdout


def test_a_supplier_and_a_customer_sharing_a_name_are_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "SUP-2", "--name", "Cafe Nile", "--role", "supplier")
    report = json.loads(invoke("--json", "report", "partners-duplicate-names").stdout)
    assert report["names"][0]["codes"] == ["CUS-1", "SUP-2"]


def test_a_book_with_no_partner_says_every_name_is_its_own(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "partners-duplicate-names")
    assert result.exit_code == 0
    assert "every partner answers to its own name" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Cafe Nile", "--role", "customer")
    target = tmp_path / "partners.csv"
    result = invoke("report", "partners-duplicate-names", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "NAME,CODES"
