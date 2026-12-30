"""The stock-turn page: how many times the holding passed through in a window."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def ship_it_all(invoke: Invoke) -> None:
    """Ship the seeded order so the item has a real shipment in the window."""
    invoke("pick", "SO-1")
    invoke("pack", "SO-1")
    invoke("ship", "SO-1")


def test_an_item_that_never_shipped_has_no_turns(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "stock-turn").stdout)
    assert found["count"] == 1
    entry = found["items"][0]
    assert entry["sku"] == "MILK-1"
    assert entry["shipped"] == "0"
    assert entry["on_hand"] == "10"
    assert entry["turns"] == 0.0
    printed = invoke("report", "stock-turn")
    assert "0.00 turns a year" in printed.stdout


def test_a_shipment_gives_a_turn_rate(invoke: Invoke) -> None:
    seed_open_order(invoke)
    ship_it_all(invoke)
    found = json.loads(invoke("--json", "report", "stock-turn").stdout)
    entry = found["items"][0]
    assert entry["shipped"] == "4"
    assert entry["on_hand"] == "6"
    assert entry["turns"] is not None
    assert entry["turns"] > 1
    printed = invoke("report", "stock-turn")
    assert "turns a year" in printed.stdout


def test_the_window_changes_the_rate(invoke: Invoke) -> None:
    seed_open_order(invoke)
    ship_it_all(invoke)
    quarter = json.loads(invoke("--json", "report", "stock-turn", "--days", "90").stdout)
    year = json.loads(invoke("--json", "report", "stock-turn", "--days", "365").stdout)
    assert quarter["items"][0]["turns"] > year["items"][0]["turns"]


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    ship_it_all(invoke)
    target = tmp_path / "turn.csv"
    printed = invoke("report", "stock-turn", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of items" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "SKU,NAME,SHIPPED,ON HAND,TURNS A YEAR"
    assert lines[1].startswith("MILK-1,Milk 1L,4,6,")
