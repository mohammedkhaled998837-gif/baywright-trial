"""The customer base: who is new, who came back, and when each relationship started."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_customer_with_no_orders_has_no_dates(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("partner", "add", "--code", "CUS-2", "--name", "Nile Cafe", "--role", "customer")
    found = json.loads(invoke("--json", "report", "customer-base", "--customers").stdout)
    assert found["count"] == 2
    quiet = [row for row in found["customers"] if row["customer"] == "CUS-2"][0]
    assert quiet["first_order"] is None
    assert quiet["last_order"] is None
    assert quiet["orders"] == 0


def test_the_first_order_is_the_day_the_relationship_started(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "customer-base", "--customers").stdout)
    entry = [row for row in found["customers"] if row["customer"] == "CUS-1"][0]
    assert entry["first_order"] is not None
    assert entry["last_order"] is not None
    assert entry["orders"] == 1


def test_a_customer_counts_as_new_once_however_often_they_order(invoke: Invoke) -> None:
    """A second order in the same month is the same relationship, not a returning one."""
    seed_open_order(invoke)
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    found = json.loads(invoke("--json", "report", "customer-base").stdout)
    assert found["count"] == 1
    month = found["months"][0]
    assert month["new"] == 1
    assert month["returning"] == 0
    printed = invoke("report", "customer-base")
    assert "1 new customers in the book" in printed.stdout


def test_an_empty_book_says_so(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "customer-base")
    assert printed.exit_code == 0
    assert "no customer has ordered yet" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "base.csv"
    printed = invoke("report", "customer-base", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of months" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "MONTH,NEW,RETURNING"
    assert lines[1].endswith(",1,0")


def test_the_customer_view_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "base-customers.csv"
    printed = invoke("report", "customer-base", "--customers", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,FIRST ORDER,LAST ORDER,ORDERS"
    assert lines[1].startswith("CUS-1,Cafe Nile,")
