"""The blocked-with-stock report: blocked items whose lots are still available."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_blocked_item_with_stock_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "set-status", "MILK-1", "blocked")
    report = json.loads(invoke("--json", "report", "items-blocked-with-lots").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "MILK-1"
    assert report["items"][0]["lots"] == 1
    assert report["items"][0]["quantity"] == "10"
    result = invoke("report", "items-blocked-with-lots")
    assert "1 blocked items still hold stock" in result.stdout


def test_an_active_item_with_stock_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "items-blocked-with-lots")
    assert result.exit_code == 0
    assert "no blocked item still holds stock" in result.stdout


def test_a_blocked_item_with_no_stock_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("item", "set-status", "SOAP-1", "blocked")
    result = invoke("report", "items-blocked-with-lots")
    assert "SOAP-1" not in result.stdout
    assert "no blocked item still holds stock" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "set-status", "MILK-1", "blocked")
    target = tmp_path / "blocked.csv"
    result = invoke("report", "items-blocked-with-lots", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,LOTS,UNITS"
