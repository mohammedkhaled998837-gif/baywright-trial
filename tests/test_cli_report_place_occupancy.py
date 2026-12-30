"""The occupancy report: how many places are actually holding stock."""

from __future__ import annotations

import json

from tests.conftest import Invoke, seed_open_order


def test_the_places_in_use_are_counted_against_the_places(invoke: Invoke) -> None:
    seed_open_order(invoke)
    report = json.loads(invoke("--json", "report", "place-occupancy").stdout)
    assert report["places"] >= 1
    assert report["in_use"] >= 1
    assert report["in_use"] <= report["places"]
    assert 0 < report["share_basis_points"] <= 10_000


def test_a_warehouse_with_no_place_says_so(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("report", "place-occupancy")
    assert result.exit_code == 0
    assert "no place has been created yet" in result.stdout


def test_the_page_reads_the_sentence_and_the_table(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "place-occupancy")
    assert result.exit_code == 0
    assert "IN USE" in result.stdout
    assert "places hold stock" in result.stdout
