"""The order cycle: how long an order waited in the building before it shipped."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def ship_a_full_order(invoke: Invoke) -> None:
    """One order, picked, packed and shipped in full."""
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")


def test_nothing_shipped_means_nothing_to_measure(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "cycle")
    assert printed.exit_code == 0
    assert "no order has shipped yet" in printed.stdout


def test_a_shipped_order_reports_the_days_it_waited(invoke: Invoke) -> None:
    ship_a_full_order(invoke)
    found = json.loads(invoke("--json", "report", "cycle").stdout)
    assert found["count"] == 1
    order = found["orders"][0]
    assert order["order"] == "SO-1"
    assert order["customer"] == "CUS-1"
    assert order["taken"] == order["shipped"]
    assert order["days"] == 0
    printed = invoke("report", "cycle")
    assert "SO-1" in printed.stdout
    assert "the slowest was SO-1 at 0 days" in printed.stdout


def test_the_customer_view_averages_the_orders(invoke: Invoke) -> None:
    ship_a_full_order(invoke)
    found = json.loads(invoke("--json", "report", "cycle", "--by-customer").stdout)
    assert found["count"] == 1
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["orders"] == 1
    assert entry["average_days"] == 0
    assert entry["worst_days"] == 0


def test_an_order_that_has_not_shipped_is_left_out(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    found = json.loads(invoke("--json", "report", "cycle").stdout)
    assert found["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    ship_a_full_order(invoke)
    target = tmp_path / "cycle.csv"
    printed = invoke("report", "cycle", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of orders" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "ORDER,CUSTOMER,TAKEN,SHIPPED,DAYS"
    assert lines[1].startswith("SO-1,CUS-1,")


def test_the_customer_view_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    ship_a_full_order(invoke)
    target = tmp_path / "cycle-customers.csv"
    printed = invoke("report", "cycle", "--by-customer", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,ORDERS,AVERAGE DAYS,WORST DAYS"
    assert lines[1] == "CUS-1,1,0,0"
