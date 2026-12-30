"""
The overfilled-locations report: shelves holding more than they may.

The book refuses a putaway that would break capacity, so a location over capacity only
appears through an import, a restore or a hand edit. The tests build that world directly.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from baywright.quantity import Quantity
from baywright.store import locations, locations_overfilled, stock
from tests.conftest import Invoke


class FakeTx:
    """A transaction the report never queries directly."""


def _world(monkeypatch: pytest.MonkeyPatch, held_milli: int, capacity_milli: int) -> None:
    monkeypatch.setattr(
        locations,
        "list_locations",
        lambda *_a, **_k: [
            SimpleNamespace(id="loc-1", code="A-01-01", capacity=Quantity(capacity_milli)),
        ],
    )
    monkeypatch.setattr(
        stock,
        "on_hand",
        lambda *_a, **_k: [
            SimpleNamespace(item_id="itm-1", location_id="loc-1", quantity=Quantity(held_milli)),
        ],
    )


def test_a_location_over_capacity_is_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, 12_000, 10_000)
    found = locations_overfilled.overfilled_locations(FakeTx())  # type: ignore[arg-type]
    assert [(row.code, row.held.format(), row.over.format()) for row in found] == [
        ("A-01-01", "12", "2")
    ]


def test_a_location_within_capacity_is_not_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    _world(monkeypatch, 10_000, 10_000)
    assert locations_overfilled.overfilled_locations(FakeTx()) == []  # type: ignore[arg-type]


def test_a_book_with_no_location_says_nothing_is_over(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "locations-overfilled")
    assert result.exit_code == 0
    assert "no location is over its capacity" in result.stdout


def test_the_page_lists_an_overfilled_location(
    invoke: Invoke, monkeypatch: pytest.MonkeyPatch
) -> None:
    _world(monkeypatch, 12_000, 10_000)
    invoke("init")
    report = json.loads(invoke("--json", "report", "locations-overfilled").stdout)
    assert report["count"] == 1
    assert report["locations"][0]["over"] == "2"
    result = invoke("report", "locations-overfilled")
    assert "1 locations are over capacity" in result.stdout


def test_the_rows_write_to_csv(
    invoke: Invoke, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _world(monkeypatch, 12_000, 10_000)
    invoke("init")
    target = tmp_path / "over.csv"
    result = invoke("report", "locations-overfilled", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "LOCATION,HELD,CAPACITY,OVER"
