"""The never-received report: items nothing ever arrived for."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_item_with_a_lot_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "items-never-received")
    assert result.exit_code == 0
    assert "every active item has arrived at least once" in result.stdout


def test_an_item_with_no_lot_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    report = json.loads(invoke("--json", "report", "items-never-received").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "SOAP-1"
    result = invoke("report", "items-never-received")
    assert "1 active items have never arrived" in result.stdout


def test_a_blocked_item_is_not_listed(invoke: Invoke) -> None:
    invoke("init")
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    invoke("item", "set-status", "SOAP-1", "blocked")
    result = invoke("report", "items-never-received")
    assert "SOAP-1" not in result.stdout
    assert "every active item has arrived at least once" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke("item", "add", "--sku", "SOAP-1", "--name", "Soap bar")
    target = tmp_path / "never.csv"
    result = invoke("report", "items-never-received", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,NAME"
