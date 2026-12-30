"""The count commands: open a location, record what is found, post the differences."""

from __future__ import annotations

import json

from tests.conftest import Invoke


def seed_two_lines(invoke: Invoke) -> None:
    """Two items, each in its own lot, both put away on one shelf."""
    invoke("init")
    invoke("item", "add", "--sku", "MILK-1", "--name", "Milk 1L", "--shelf-life-days", "30")
    invoke("item", "add", "--sku", "BREAD-1", "--name", "Bread")
    invoke("partner", "add", "--code", "SUP-1", "--name", "Nile Dairy", "--role", "supplier")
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
        "100",
        "--max-lots",
        "5",
        "--mixed-items",
    )
    invoke("receipt", "add", "--number", "DN-1", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-1",
        "--item",
        "MILK-1",
        "--quantity",
        "10",
        "--lot",
        "L-1",
        "--expires",
        "2027-01-15",
    )
    invoke("receipt", "add-line", "DN-1", "--item", "BREAD-1", "--quantity", "6", "--lot", "B-1")
    invoke("receipt", "post", "DN-1")
    invoke("putaway", "place", "--item", "MILK-1", "--quantity", "10", "--lot", "L-1")
    invoke("putaway", "place", "--item", "BREAD-1", "--quantity", "6", "--lot", "B-1")


def test_opening_a_count_reports_the_lines_it_snapshotted(invoke: Invoke) -> None:
    seed_two_lines(invoke)
    result = invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    assert result.exit_code == 0
    assert result.stdout.strip() == "count CNT-1 opened for A-01-01: 2 lines"


def test_recording_a_quantity_reports_the_variance(invoke: Invoke) -> None:
    seed_two_lines(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    result = invoke(
        "count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "9"
    )
    assert result.exit_code == 0
    assert "variance -1" in result.stdout


def test_posting_writes_the_correction_into_the_ledger(invoke: Invoke) -> None:
    seed_two_lines(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "9")
    invoke("count", "record", "CNT-1", "--item", "BREAD-1", "--lot", "B-1", "--counted", "6")
    result = invoke("count", "post", "CNT-1")
    assert result.exit_code == 0
    assert result.stdout.strip() == "posted CNT-1: 2 lines, 1 corrections, variance -1"
    held = json.loads(invoke("--json", "stock", "on-hand", "--item", "MILK-1").stdout)
    assert sum(float(entry["quantity"]) for entry in held["stock"]) == 9


def test_posting_refuses_while_a_line_is_uncounted(invoke: Invoke) -> None:
    seed_two_lines(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "9")
    result = invoke("count", "post", "CNT-1")
    assert result.exit_code != 0
    assert "has to be counted" in result.stderr


def test_showing_a_count_prints_the_expected_counted_and_variance(invoke: Invoke) -> None:
    seed_two_lines(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    invoke("count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "9")
    result = invoke("count", "show", "CNT-1")
    assert result.exit_code == 0
    assert "EXPECTED" in result.stdout
    assert "MILK-1" in result.stdout
    assert "L-1" in result.stdout
    assert "9" in result.stdout


def test_listing_counts_shows_the_location_code(invoke: Invoke) -> None:
    seed_two_lines(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    listed = json.loads(invoke("--json", "count", "list").stdout)
    assert listed["count"] == 1
    assert listed["counts"][0]["number"] == "CNT-1"
    table = invoke("count", "list")
    assert "A-01-01" in table.stdout


def test_a_negative_counted_quantity_is_refused(invoke: Invoke) -> None:
    seed_two_lines(invoke)
    invoke("count", "open", "--number", "CNT-1", "--location", "A-01-01")
    result = invoke(
        "count", "record", "CNT-1", "--item", "MILK-1", "--lot", "L-1", "--counted", "-2"
    )
    assert result.exit_code == 2
    assert "cannot be negative" in result.stderr
