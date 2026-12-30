"""The capped-but-ordering report: customers limited to zero still in the book."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_capped_customer_with_an_order_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0")
    report = json.loads(invoke("--json", "report", "partners-zero-limit-ordered").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    assert report["customers"][0]["orders"] == 1
    result = invoke("report", "partners-zero-limit-ordered")
    assert "1 capped customers still have orders" in result.stdout


def test_a_capped_customer_with_no_order_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0")
    result = invoke("report", "partners-zero-limit-ordered")
    assert result.exit_code == 0
    assert "no capped customer has an order in the book" in result.stdout


def test_an_uncapped_customer_with_an_order_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "5000.00")
    result = invoke("report", "partners-zero-limit-ordered")
    assert "CUS-1" not in result.stdout
    assert "no capped customer has an order in the book" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("partner", "credit-limit", "CUS-1", "--amount", "0")
    target = tmp_path / "capped.csv"
    result = invoke("report", "partners-zero-limit-ordered", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CODE,NAME,ORDERS"
