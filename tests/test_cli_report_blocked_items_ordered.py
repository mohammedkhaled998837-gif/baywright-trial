"""The blocked-but-ordered report: blocked items still on live orders."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_blocked_item_on_an_open_order_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "set-status", "MILK-1", "blocked")
    report = json.loads(invoke("--json", "report", "blocked-items-ordered").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "MILK-1"
    assert report["items"][0]["orders"] == 1
    result = invoke("report", "blocked-items-ordered")
    assert "1 blocked items are still on live orders" in result.stdout


def test_an_active_item_on_an_order_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "blocked-items-ordered")
    assert result.exit_code == 0
    assert "no blocked item is on a live order" in result.stdout


def test_a_blocked_item_with_no_order_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("item", "set-status", "SOAP-1", "blocked")
    result = invoke("report", "blocked-items-ordered")
    assert "SOAP-1" not in result.stdout
    assert "no blocked item is on a live order" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "set-status", "MILK-1", "blocked")
    target = tmp_path / "blocked.csv"
    result = invoke("report", "blocked-items-ordered", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,NAME,ORDERS"
