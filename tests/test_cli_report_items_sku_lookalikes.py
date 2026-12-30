"""The lookalike-SKU report: two items whose SKUs read the same.

The book refuses a SKU that reads like one already stored, so two spellings of one SKU only appear
through an import, a restore or a hand edit. The tests build that world directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.store import items, items_sku_lookalikes
from tests.conftest import Invoke


class FakeTx:
    """A transaction the report never queries directly."""


def _world(monkeypatch: pytest.MonkeyPatch, skus: list[str]) -> None:
    monkeypatch.setattr(
        items,
        "list_items",
        lambda *_a, **_k: [SimpleNamespace(sku=sku, name=sku) for sku in skus],
    )


def test_two_spellings_of_one_sku_are_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["MILK-1", " milk-1 ", "SOAP-1"])
    found = items_sku_lookalikes.lookalikes(FakeTx())  # type: ignore[arg-type]
    assert [(row.shape, row.skus) for row in found] == [("milk-1", (" milk-1 ", "MILK-1"))]


def test_items_with_their_own_skus_are_not_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["MILK-1", "SOAP-1"])
    assert items_sku_lookalikes.lookalikes(FakeTx()) == []  # type: ignore[arg-type]


def test_a_book_with_no_item_says_every_sku_reads_as_its_own(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "items-sku-lookalikes")
    assert result.exit_code == 0
    assert "every SKU reads as its own" in result.stdout


def test_the_page_lists_a_lookalike(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, ["MILK-1", "milk-1"])
    invoke("init")
    report = json.loads(invoke("--json", "report", "items-sku-lookalikes").stdout)
    assert report["count"] == 1
    assert report["skus"][0]["shape"] == "milk-1"
    result = invoke("report", "items-sku-lookalikes")
    assert "1 SKUs read the same as another item's" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _world(monkeypatch, ["MILK-1", "milk-1"])
    invoke("init")
    target = tmp_path / "skus.csv"
    result = invoke("report", "items-sku-lookalikes", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SHAPE,SKUS"
