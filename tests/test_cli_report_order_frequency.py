"""The order-rhythm page: how often each customer orders and how big the orders are."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tests.conftest import Invoke, seed_open_order

TODAY = datetime.now(tz=timezone.utc).date()


def test_a_customer_with_no_orders_has_no_row(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "order-frequency")
    assert printed.exit_code == 0
    assert "no customer ordered in the last" in printed.stdout


def test_an_order_is_counted_with_its_quantity(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "order-frequency").stdout)
    assert found["count"] == 1
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["name"] == "Cafe Nile"
    assert entry["orders"] == 1
    assert entry["quantity"] == "4"
    assert entry["average"] == "4"
    assert entry["last_order"] is not None
    printed = invoke("report", "order-frequency")
    assert "CUS-1" in printed.stdout
    assert "customers ordering inside" in printed.stdout


def test_a_second_order_raises_the_count_and_lowers_the_average(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "2")
    found = json.loads(invoke("--json", "report", "order-frequency").stdout)
    entry = found["customers"][0]
    assert entry["orders"] == 2
    assert entry["quantity"] == "6"
    assert entry["average"] == "3"


def test_the_window_decides_which_orders_count(invoke: Invoke) -> None:
    """An order placed today is inside a window that reaches back a day, not one that does not."""
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "order-frequency", "--days", "1").stdout)
    assert found["count"] == 1
    wide = json.loads(
        invoke(
            "--json",
            "report",
            "order-frequency",
            "--days",
            "1",
            "--as-of",
            (TODAY + timedelta(days=10)).isoformat(),
        ).stdout
    )
    assert wide["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "frequency.csv"
    printed = invoke("report", "order-frequency", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,ORDERS,QUANTITY,AVERAGE,LAST ORDER"
    assert lines[1].startswith("CUS-1,Cafe Nile,1,4,4,")
