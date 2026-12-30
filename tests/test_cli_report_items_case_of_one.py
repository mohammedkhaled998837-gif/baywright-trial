"""
The case-of-one report: items whose case size is one.

The book refuses a case size below two, so a case of one only appears through an import, a
restore or a hand edit. The tests build that world directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.store import items, items_case_of_one
from tests.conftest import Invoke


class FakeTx:
    """A transaction the report never queries directly."""


def _world(monkeypatch: pytest.MonkeyPatch, cases: list[int | None]) -> None:
    monkeypatch.setattr(
        items,
        "list_items",
        lambda *_a, **_k: [
            SimpleNamespace(sku=f"SKU-{index}", name=f"Item {index}", units_per_case=case)
            for index, case in enumerate(cases)
        ],
    )


def test_a_case_of_one_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [1, 12, None])
    found = items_case_of_one.items_with_case_of_one(FakeTx())  # type: ignore[arg-type]
    assert [row.sku for row in found] == ["SKU-0"]


def test_a_real_case_is_not_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [12, None])
    assert items_case_of_one.items_with_case_of_one(FakeTx()) == []  # type: ignore[arg-type]


def test_a_book_with_no_item_says_none_is_a_case_of_one(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "items-case-of-one")
    assert result.exit_code == 0
    assert "no active item has a case size of one" in result.stdout


def test_the_page_lists_a_case_of_one(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [1])
    invoke("init")
    report = json.loads(invoke("--json", "report", "items-case-of-one").stdout)
    assert report["count"] == 1
    assert report["items"][0]["sku"] == "SKU-0"
    result = invoke("report", "items-case-of-one")
    assert "1 active items have a case size of one" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _world(monkeypatch, [1])
    invoke("init")
    target = tmp_path / "cases.csv"
    result = invoke("report", "items-case-of-one", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,NAME"
