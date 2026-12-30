"""The idle-partner page: records nothing has ever happened to."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_used_partner_is_not_idle(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "idle-partners").stdout)
    assert all(entry["code"] != "CUS-1" for entry in found["partners"])


def test_a_new_customer_with_no_orders_is_idle(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    found = json.loads(invoke("--json", "report", "idle-partners").stdout)
    codes = [entry["code"] for entry in found["partners"]]
    assert "CUS-2" in codes
    entry = [row for row in found["partners"] if row["code"] == "CUS-2"][0]
    assert entry["roles"] == ["customer"]
    assert entry["last_activity"] is None
    printed = invoke("report", "idle-partners")
    assert "CUS-2" in printed.stdout
    assert "partners with nothing recorded against them" in printed.stdout


def test_a_supplier_that_delivered_is_still_listed(invoke: Invoke) -> None:
    """Suppliers have no orders or bills, so the page states the record rather than judging it."""
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "idle-partners").stdout)
    assert any("supplier" in entry["roles"] for entry in found["partners"])


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    target = tmp_path / "idle.csv"
    printed = invoke("report", "idle-partners", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CODE,NAME,ROLES,CREATED,LAST ACTIVITY"
