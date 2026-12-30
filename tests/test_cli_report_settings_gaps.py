"""The settings page: which customers nobody has assessed yet."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_with_nothing_agreed_is_listed_three_times_over(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "settings-gaps").stdout)
    assert found["count"] == 1
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["missing"] == ["limit", "terms", "late-fee policy"]
    printed = invoke("report", "settings-gaps")
    assert "CUS-1" in printed.stdout
    assert "1 customers have something nobody agreed" in printed.stdout


def test_agreeing_a_setting_takes_it_off_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
    found = json.loads(invoke("--json", "report", "settings-gaps").stdout)
    assert found["customers"][0]["missing"] == ["limit", "late-fee policy"]


def test_a_fully_assessed_customer_leaves_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "terms", "CUS-1", "--days", "30")
    invoke("partner", "credit-limit", "CUS-1", "--amount", "5000.00")
    invoke("partner", "late-fee", "CUS-1", "--rate", "1.50", "--grace", "7")
    found = json.loads(invoke("--json", "report", "settings-gaps").stdout)
    assert found["count"] == 0
    printed = invoke("report", "settings-gaps")
    assert "every customer has a limit, terms and a late-fee policy" in printed.stdout


def test_a_supplier_is_not_a_customer_to_assess(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "settings-gaps").stdout)
    assert [entry["customer"] for entry in found["customers"]] == ["CUS-1"]


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "gaps.csv"
    printed = invoke("report", "settings-gaps", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,MISSING"
    assert lines[1] == 'CUS-1,Cafe Nile,"limit, terms, late-fee policy"'
