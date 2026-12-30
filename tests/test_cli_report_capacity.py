"""The capacity page: the locations with no room left."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_a_roomy_warehouse_has_nothing_full(invoke: Invoke) -> None:
    seed_open_order(invoke)
    printed = invoke("report", "capacity")
    assert printed.exit_code == 0
    assert "no location is at" in printed.stdout


def test_a_location_at_its_limit_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke, stocked="100")
    found = json.loads(invoke("--json", "report", "capacity").stdout)
    assert found["count"] == 1
    entry = found["locations"][0]
    assert entry["location"] == "A-01-01"
    assert entry["capacity"] == "100"
    assert entry["used"] == "100"
    assert entry["free"] == "0"
    assert entry["full"] == 1.0
    printed = invoke("report", "capacity")
    assert "A-01-01" in printed.stdout
    assert "100.0%" in printed.stdout


def test_the_threshold_decides_what_counts(invoke: Invoke) -> None:
    seed_open_order(invoke)
    roomy = json.loads(invoke("--json", "report", "capacity", "--full", "0.05").stdout)
    assert roomy["count"] >= 1
    strict = json.loads(invoke("--json", "report", "capacity", "--full", "0.99").stdout)
    assert strict["count"] == 0


def test_the_page_can_be_written_as_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke, stocked="100")
    target = tmp_path / "capacity.csv"
    printed = invoke("report", "capacity", "--csv", str(target))
    assert printed.exit_code == 0
    assert "wrote 1 rows of locations" in printed.stdout
    lines = target.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "LOCATION,KIND,CAPACITY,USED,FREE,FULL"
    assert lines[1] == "A-01-01,pick,100,100,0,100.0%"
