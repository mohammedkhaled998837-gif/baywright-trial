"""The held-but-ordering report: held customers still in the book."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_held_customer_with_an_order_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "overdue")
    report = json.loads(invoke("--json", "report", "held-partners-ordered").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    assert report["customers"][0]["orders"] == 1
    result = invoke("report", "held-partners-ordered")
    assert "1 held customers still have orders" in result.stdout


def test_a_held_customer_with_no_order_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke("partner", "hold", "CUS-1", "--reason", "overdue")
    result = invoke("report", "held-partners-ordered")
    assert result.exit_code == 0
    assert "no held customer has an order in the book" in result.stdout


def test_an_ordering_customer_with_no_hold_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "held-partners-ordered")
    assert "CUS-1" not in result.stdout
    assert "no held customer has an order in the book" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "hold", "CUS-1", "--reason", "overdue")
    target = tmp_path / "held.csv"
    result = invoke("report", "held-partners-ordered", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME,ORDERS"
