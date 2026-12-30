"""The several-orders report: customers with more than one order waiting."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def _second_order(invoke: Invoke) -> None:
    """Another open order for the seeded customer."""
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "2")
    invoke("order", "open", "SO-2")


def test_a_customer_with_two_orders_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_order(invoke)
    report = json.loads(invoke("--json", "report", "orders-same-customer-open").stdout)
    assert report["count"] == 1
    assert report["customers"][0]["code"] == "CUS-1"
    assert report["customers"][0]["orders"] == 2
    assert report["customers"][0]["numbers"] == "SO-1, SO-2"
    result = invoke("report", "orders-same-customer-open")
    assert "1 customers have more than one order waiting" in result.stdout


def test_a_customer_with_one_order_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "orders-same-customer-open")
    assert result.exit_code == 0
    assert "no customer has more than one order waiting" in result.stdout


def test_a_shipped_order_does_not_count(invoke: Invoke) -> None:
    seed_open_order(invoke)
    _second_order(invoke)
    invoke("allocate", "SO-2")
    invoke("pick", "SO-2")
    invoke("pack", "SO-2")
    invoke("ship", "SO-2")
    result = invoke("report", "orders-same-customer-open")
    assert "no customer has more than one order waiting" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    _second_order(invoke)
    target = tmp_path / "orders.csv"
    result = invoke("report", "orders-same-customer-open", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "CUSTOMER,ORDERS,NUMBERS"
