"""The undated-orders report: open orders nobody gave a date."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_undated_open_order_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "orders-no-requested").stdout)
    assert report["count"] == 1
    assert report["orders"][0]["number"] == "SO-1"
    result = invoke("report", "orders-no-requested")
    assert "1 open orders have no requested date" in result.stdout


def test_a_dated_open_order_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L")
    invoke("order", "add", "--number", "SO-2", "--customer", "CUS-1", "--requested", "2026-03-05")
    invoke("order", "add-line", "SO-2", "--item", "MILK-1", "--quantity", "4")
    invoke("order", "open", "SO-2")
    result = invoke("report", "orders-no-requested")
    assert result.exit_code == 0
    assert "every open order has a requested date" in result.stdout


def test_a_draft_order_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("partner", "add", "--code", "CUS-1", "--name", "Cafe Nile", "--role", "customer")
    invoke("order", "add", "--number", "SO-3", "--customer", "CUS-1")
    result = invoke("report", "orders-no-requested")
    assert "SO-3" not in result.stdout
    assert "every open order has a requested date" in result.stdout


def test_a_book_with_no_order_says_every_order_has_a_date(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "orders-no-requested")
    assert result.exit_code == 0
    assert "every open order has a requested date" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "undated.csv"
    result = invoke("report", "orders-no-requested", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "ORDER,CUSTOMER,OPENED,DAYS OPEN"
