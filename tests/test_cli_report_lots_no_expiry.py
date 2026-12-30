"""
The undated-lots report: lots of a dated item with no expiry date.

The book refuses to post an undated line for a dated item, so a lot like this only appears
through an import, a restore or a hand edit. The tests build that world directly instead of
going through the CLI.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.store import items, lots, lots_no_expiry
from tests.conftest import Invoke


class FakeTx:
    """A transaction the store never queries directly for this report."""


def _lot(code: str, item_id: str, expires_at: datetime | None) -> SimpleNamespace:
    return SimpleNamespace(
        code=code,
        item_id=item_id,
        expires_at=expires_at,
        received_at=datetime(2026, 3, 2, 8, 0, tzinfo=timezone.utc),
    )


def _world(monkeypatch: pytest.MonkeyPatch, rows: list[SimpleNamespace], dated: bool) -> None:
    monkeypatch.setattr(lots, "list_lots", lambda *_a, **_k: rows)
    monkeypatch.setattr(items, "skus_by_id", lambda *_a, **_k: {"itm-1": "MILK-1"})
    monkeypatch.setattr(
        items,
        "list_items",
        lambda *_a, **_k: [
            SimpleNamespace(id="itm-1", shelf_life_days=10 if dated else None),
        ],
    )


def test_an_undated_lot_of_a_dated_item_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [_lot("L-9", "itm-1", None)], dated=True)
    found = lots_no_expiry.lots_without_expiry(FakeTx())  # type: ignore[arg-type]
    assert [(row.code, row.sku) for row in found] == [("L-9", "MILK-1")]


def test_a_dated_lot_is_not_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    when = datetime(2026, 3, 12, 8, 0, tzinfo=timezone.utc)
    _world(monkeypatch, [_lot("L-9", "itm-1", when)], dated=True)
    assert lots_no_expiry.lots_without_expiry(FakeTx()) == []  # type: ignore[arg-type]


def test_an_undated_lot_of_an_undated_item_is_not_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [_lot("L-5", "itm-1", None)], dated=False)
    assert lots_no_expiry.lots_without_expiry(FakeTx()) == []  # type: ignore[arg-type]


def test_a_book_with_no_lot_says_every_lot_is_dated(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "lots-no-expiry")
    assert result.exit_code == 0
    assert "every live lot of a dated item carries an expiry date" in result.stdout


def test_the_page_lists_an_undated_lot(invoke: Invoke, monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, [_lot("L-9", "itm-1", None)], dated=True)
    invoke("init")
    report = json.loads(invoke("--json", "report", "lots-no-expiry").stdout)
    assert report["count"] == 1
    assert report["lots"][0]["sku"] == "MILK-1"
    result = invoke("report", "lots-no-expiry")
    assert "1 lots of dated items carry no expiry date" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _world(monkeypatch, [_lot("L-9", "itm-1", None)], dated=True)
    invoke("init")
    target = tmp_path / "lots.csv"
    result = invoke("report", "lots-no-expiry", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOT,SKU,RECEIVED AT"
