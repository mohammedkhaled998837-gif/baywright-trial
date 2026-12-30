"""The occupancy report: how much of every location is in use."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_occupancy_shows_what_is_used_and_what_is_free(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "occupancy").stdout)
    shelf = next(place for place in report["locations"] if place["code"] == "A-01-01")
    assert shelf["capacity"] == "100"
    assert shelf["used"] == "10"
    assert shelf["free"] == "90"
    assert shelf["utilisation"] == 0.1


def test_an_empty_location_is_reported_as_empty(invoke: Invoke) -> None:
    invoke("init")
    invoke(
        "location",
        "add",
        "--code",
        "A-01-01",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "50",
    )
    report = json.loads(invoke("--json", "report", "occupancy").stdout)
    assert report["locations"][0]["used"] == "0"
    assert report["locations"][0]["utilisation"] == 0.0


def test_the_table_names_every_column(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "occupancy")
    assert result.exit_code == 0
    for header in ("LOCATION", "KIND", "CAPACITY", "USED", "FREE", "FILL"):
        assert header in result.stdout
