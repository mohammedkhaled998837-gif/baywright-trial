"""The basket page: how many different items each customer's orders hold."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_empty_book_has_no_baskets(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "basket")
    assert printed.exit_code == 0
    assert "no customer ordered in the last" in printed.stdout


def test_one_order_of_one_item_is_a_basket_of_one(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "basket").stdout)
    assert found["count"] == 1
    entry = found["customers"][0]
    assert entry["customer"] == "CUS-1"
    assert entry["items"] == 1
    assert entry["orders"] == 1
    assert entry["per_order"] == 1.0


def test_a_second_item_widens_the_basket(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "BOLT-M8", "--name", "Hex bolt M8")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "1")
    invoke("order", "add-line", "SO-2", "--item", "BOLT-M8", "--quantity", "2")
    found = json.loads(invoke("--json", "report", "basket").stdout)
    entry = found["customers"][0]
    assert entry["items"] == 2
    assert entry["orders"] == 2
    assert entry["per_order"] == 1.0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "basket.csv"
    printed = invoke("report", "basket", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of customers" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "CUSTOMER,NAME,ITEMS,ORDERS,PER ORDER"
    assert lines[1] == "CUS-1,Cafe Nile,1,1,1.00"
