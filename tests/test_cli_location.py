"""The location commands: registration, listing, lookup and refusals."""

from __future__ import annotations

import json

from tests.conftest import CliResult, Invoke


def add_location(invoke: Invoke, *extra: str, code: str = "A-01-01") -> CliResult:
    return invoke(
        "location",
        "add",
        "--code",
        code,
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "500",
        *extra,
    )


def test_a_location_is_created_with_its_coordinate(invoke: Invoke) -> None:
    invoke("init")
    result = add_location(invoke)
    assert result.exit_code == 0
    assert "location A-01-01 created (01-01-01, capacity 500)" in result.stdout


def test_a_location_code_is_normalised(invoke: Invoke) -> None:
    invoke("init")
    result = invoke(
        "location",
        "add",
        "--code",
        "b-2-3",
        "--aisle",
        "2",
        "--bay",
        "2",
        "--level",
        "3",
        "--capacity",
        "12.5",
    )
    assert result.exit_code == 0
    assert "location B-2-3 created (02-02-03, capacity 12.5)" in result.stdout


def test_json_output_carries_the_whole_record(invoke: Invoke) -> None:
    invoke("init")
    result = invoke(
        "--json",
        "location",
        "add",
        "--code",
        "A-01-02",
        "--aisle",
        "1",
        "--bay",
        "1",
        "--level",
        "2",
        "--capacity",
        "40",
        "--kind",
        "bulk",
        "--storage",
        "chilled",
        "--max-lots",
        "4",
        "--mixed-items",
    )
    payload = json.loads(result.stdout)
    assert payload["code"] == "A-01-02"
    assert payload["kind"] == "bulk"
    assert payload["storage_requirement"] == "chilled"
    assert payload["max_lots"] == 4
    assert payload["allow_mixed_items"] is True
    assert payload["allow_mixed_lots"] is True


def test_a_location_that_forbids_mixed_lots_holds_one(invoke: Invoke) -> None:
    invoke("init")
    result = add_location(invoke, "--single-lot", "--max-lots", "2")
    assert result.exit_code == 2
    assert "error [input]" in result.stderr


def test_an_impossible_capacity_is_refused(invoke: Invoke) -> None:
    invoke("init")
    result = invoke(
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
        "0",
    )
    assert result.exit_code == 2
    assert "error [input]" in result.stderr


def test_a_duplicate_code_is_a_conflict(invoke: Invoke) -> None:
    invoke("init")
    add_location(invoke)
    result = add_location(invoke)
    assert result.exit_code == 1
    assert "error [conflict]" in result.stderr


def test_locations_list_in_pick_order(invoke: Invoke) -> None:
    invoke("init")
    add_location(invoke, code="A-02-01")
    add_location(invoke, code="A-01-01")
    result = invoke("location", "list")
    assert result.exit_code == 0
    lines = [line for line in result.stdout.splitlines() if line.startswith("A-")]
    assert [line.split()[0] for line in lines] == ["A-01-01", "A-02-01"]


def test_an_empty_warehouse_lists_nothing(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("location", "list")
    assert result.exit_code == 0
    assert "no locations" in result.stdout


def test_a_location_is_shown_by_code_in_any_case(invoke: Invoke) -> None:
    invoke("init")
    add_location(invoke)
    result = invoke("--json", "location", "show", "a-01-01")
    assert result.exit_code == 0
    assert json.loads(result.stdout)["code"] == "A-01-01"


def test_showing_a_missing_location_is_an_error(invoke: Invoke) -> None:
    invoke("init")
    result = invoke("location", "show", "ZZ-99")
    assert result.exit_code == 2
    assert "error [not_found]" in result.stderr
