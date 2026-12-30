"""The empty-location page: space that is being paid for and not used."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_an_empty_warehouse_has_every_location_spare(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "empty-locations").stdout)
    codes = [entry["location"] for entry in found["locations"]]
    assert "STAGE-1" in codes
    assert "A-01-01" not in codes


def test_a_location_holding_stock_leaves_the_page(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "empty-locations").stdout)
    assert all(entry["location"] != "A-01-01" for entry in found["locations"])
    printed = invoke("report", "empty-locations")
    assert "STAGE-1" in printed.stdout
    assert "empty locations" in printed.stdout


def test_the_capacity_is_added_up(invoke: Invoke) -> None:
    seed_open_order(invoke)
    found = json.loads(invoke("--json", "report", "empty-locations").stdout)
    assert found["count"] >= 1
    assert found["capacity"] != "0"


def test_a_full_warehouse_says_nothing_is_spare(invoke: Invoke) -> None:
    invoke("init")
    printed = invoke("report", "empty-locations")
    assert printed.exit_code == 0
    assert "every location is holding something" in printed.stdout


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    target = tmp_path / "empty.csv"
    printed = invoke("report", "empty-locations", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "LOCATION,KIND,CAPACITY"
    assert lines[1].startswith("STAGE-1,staging,")
