"""The negative-stock report: items the ledger says are holding less than nothing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from baywright.store import negative_stock
from tests.conftest import Invoke, seed_open_order


def test_a_healthy_ledger_has_no_negative_item(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "negative-stock")
    assert result.exit_code == 0
    assert "no item is holding less than nothing" in result.stdout


def test_a_book_with_nothing_says_the_same(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "negative-stock")
    assert result.exit_code == 0
    assert "no item is holding less than nothing" in result.stdout


def test_the_page_reads_the_table_when_it_has_rows(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        negative_stock,
        "items_below_zero",
        lambda _tx: [negative_stock.NegativeItem(sku="MILK-1", units=-4, places=1)],
    )
    invoke("init")
    result = invoke("report", "negative-stock")
    assert result.exit_code == 0
    assert "PLACES" in result.stdout
    assert "MILK-1" in result.stdout
    assert "by 4 units" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        negative_stock,
        "items_below_zero",
        lambda _tx: [negative_stock.NegativeItem(sku="MILK-1", units=-4, places=1)],
    )
    invoke("init")
    target = tmp_path / "negative.csv"
    result = invoke("report", "negative-stock", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS,PLACES"


def test_the_json_shape_carries_the_count(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        negative_stock,
        "items_below_zero",
        lambda _tx: [negative_stock.NegativeItem(sku="MILK-1", units=-4, places=1)],
    )
    invoke("init")
    report = json.loads(invoke("--json", "report", "negative-stock").stdout)
    assert report["count"] == 1
    assert report["items"][0]["units"] == -4
