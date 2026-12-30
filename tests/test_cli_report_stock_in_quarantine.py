"""The quarantined-stock report: units nobody trusts yet."""

from __future__ import annotations

import json
from pathlib import Path

from tests.conftest import Invoke, seed_open_order


def test_stock_in_quarantine_is_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "location",
        "add",
        "--code",
        "Q-1",
        "--aisle",
        "9",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "50",
        "--kind",
        "quarantine",
    )
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "3",
        "--lot",
        "L-2",
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "post", "DN-2")
    invoke(
        "putaway",
        "place",
        "--item",
        "MILK-1",
        "--quantity",
        "3",
        "--lot",
        "L-2",
        "--location",
        "Q-1",
    )
    report = json.loads(invoke("--json", "report", "stock-in-quarantine").stdout)
    assert report["count"] == 1
    assert report["stock"][0]["sku"] == "MILK-1"
    assert report["stock"][0]["quantity"] == "3"
    result = invoke("report", "stock-in-quarantine")
    assert "1 items are held in quarantine" in result.stdout


def test_a_book_with_no_quarantine_says_nothing_is_held(invoke: Invoke) -> None:
    seed_open_order(invoke)
    result = invoke("report", "stock-in-quarantine")
    assert result.exit_code == 0
    assert "nothing is held in quarantine" in result.stdout


def test_a_quarantine_location_with_no_stock_is_not_listed(invoke: Invoke) -> None:
    seed_open_order(invoke)
    invoke(
        "location",
        "add",
        "--code",
        "Q-1",
        "--aisle",
        "9",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "50",
        "--kind",
        "quarantine",
    )
    result = invoke("report", "stock-in-quarantine")
    assert result.exit_code == 0
    assert "nothing is held in quarantine" in result.stdout


def test_the_rows_write_to_csv(invoke: Invoke, tmp_path: Path) -> None:
    seed_open_order(invoke)
    invoke(
        "location",
        "add",
        "--code",
        "Q-1",
        "--aisle",
        "9",
        "--bay",
        "1",
        "--level",
        "1",
        "--capacity",
        "50",
        "--kind",
        "quarantine",
    )
    invoke("receipt", "add", "--number", "DN-2", "--supplier", "SUP-1")
    invoke(
        "receipt",
        "add-line",
        "DN-2",
        "--item",
        "MILK-1",
        "--quantity",
        "3",
        "--lot",
        "L-2",
        "--expires",
        "2027-06-01",
    )
    invoke("receipt", "post", "DN-2")
    invoke(
        "putaway",
        "place",
        "--item",
        "MILK-1",
        "--quantity",
        "3",
        "--lot",
        "L-2",
        "--location",
        "Q-1",
    )
    target = tmp_path / "quarantine.csv"
    result = invoke("report", "stock-in-quarantine", "--csv", str(target))
    assert result.exit_code == 0
    assert target.read_text().splitlines()[0] == "SKU,UNITS,PLACES"
