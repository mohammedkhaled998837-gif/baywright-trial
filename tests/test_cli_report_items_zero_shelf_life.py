"""The expires-on-arrival report: items with a shelf life of no days.

The book refuses a shelf life of zero days on an item, so a zero only appears through an import, a
restore or a hand edit. The tests build that world directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.store import items, items_zero_shelf_life
from tests.conftest import Invoke


class FakeTx:
    """A transaction the report never queries directly."""


def _world(monkeypatch: pytest.MonkeyPatch, shelf_lives: list[int | None]) -> None:
    monkeypatch.setattr(
        items,
        "list_items",
        lambda *_a, **_k: [
            SimpleNamespace(sku=f"SKU-{index}", name=f"Item {index}", shelf_life_days=days)
            for index, days in enumerate(shelf_lives)
        ],
    )


def test_a_zero_shelf_life_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [0, 10, None])
    found = items_zero_shelf_life.items_with_zero_shelf_life(FakeTx())  # type: ignore[arg-type]
    assert [row.sku for row in found] == ["SKU-0"]


def test_no_shelf_life_is_not_a_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [None, 10])
    assert items_zero_shelf_life.items_with_zero_shelf_life(FakeTx()) == []  # type: ignore[arg-type]


def test_a_book_with_no_item_says_none_expire_on_arrival(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "items-zero-shelf-life")
    assert result.exit_code == 0
    assert "no active item has a shelf life of zero days" in result.stdout


def test_the_page_lists_a_zero(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [0])
    invoke("init")
    report = json.loads(invoke("--json", "report", "items-zero-shelf-life").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "SKU-0"
    result = invoke("report", "items-zero-shelf-life")
    assert "1 active items expire the day they arrive" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _world(monkeypatch, [0])
    invoke("init")
    target = tmp_path / "zero.csv"
    result = invoke("report", "items-zero-shelf-life", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,NAME"
